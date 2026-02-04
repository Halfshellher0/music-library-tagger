
import requests

from difflib import SequenceMatcher
from PIL import Image


def _similarity(a, b):
  """Calculate similarity ratio between two strings (0-1)."""
  return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def _find_artist(artist_name, country_code):
  """
  Step 1: Find the artist and get their iTunes artist ID.

  Args:
    artist_name: Name of the artist
    country_code: iTunes country code

  Returns:
    Artist ID or None if not found
  """
  base_url = "https://itunes.apple.com/search"
  
  params = {
    'term': artist_name,
    'entity': 'allArtist',
    'attribute': 'allArtistTerm',
    'country': country_code,
    'limit': 10
  }

  try:
    response = requests.get(base_url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    if data['resultCount'] == 0:
      return None

    # Find best matching artist
    best_match = None
    best_score = 0

    for result in data['results']:
      artist = result.get('artistName', '')
      score = _similarity(artist_name, artist)

      if score > best_score:
        best_score = score
        best_match = result
    
    if best_match:
      return best_match.get('artistId')

    return None

  except requests.exceptions.RequestException as e:
    return None

def _get_artist_albums(artist_id, country_code):
  """
  Step 2: Get all albums for a specific artist using their ID.
  
  Args:
    artist_id: iTunes artist ID
    country_code: iTunes country code
  
  Returns:
    List of album dictionaries or None
  """
  base_url = "https://itunes.apple.com/lookup"
  
  params = {
    'id': artist_id,
    'entity': 'album',
    'limit': 200,
    'country': country_code,
  }

  try:
    response = requests.get(base_url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    if data['resultCount'] <= 1:
      return None

    albums = [item for item in data['results'] if item.get('wrapperType') == 'collection']
    return albums
  
  except requests.exceptions.RequestException as e:
    return None

def _find_best_album_match(albums, album_name):
  """
  Find the best matching album from a list of albums.

  Args:
    albums: List of album dictionaries
    album_name: Name of the album to match

  Returns:
    Best matching album dictionary or None
  """
  if not albums:
    return None

  scored_albums = []

  for album in albums:
    title = album.get('collectionName', '')
    score = _similarity(album_name, title)

    scored_albums.append({
      'score': score,
      'album': album
    })

  scored_albums.sort(key=lambda x: x['score'], reverse=True)
  
  best = scored_albums[0]

  if best['score'] >= 0.8:
    return best['album']

  return None

def _get_highest_resolution_url(artwork_url):
  """
  Convert an mzstatic image/thumb URL to the simplified a1.mzstatic.com/r40 URL.
  """
  parts = artwork_url.split('/')

  if parts[-1].endswith("bb.jpg"):
    parts = parts[:-1]

  try:
    thumb_index = parts.index("thumb")
  except ValueError:
    raise ValueError("URL doesn't match the expected pattern")

  music_path = parts[thumb_index+1:]
  new_base = "https://a1.mzstatic.com/r40"
  new_url = "/".join([new_base] + music_path)

  return new_url

def _get_image_dimensions(url):
  """
  Download image and get its dimensions.
  
  Args:
    url: URL of the image
    
  Returns:
    Tuple of (width, height) or None if failed
  """
  try:
    response = requests.get(url, timeout=30, stream=True)
    response.raise_for_status()
    
    img = Image.open(response.raw)
    return img.size
    
  except Exception as e:
    return None

def _download_artwork(url, output_path):
  """
  Download artwork from URL and save to file.

  Args:
    url: URL of the artwork
    output_path: Path to save the image

  Returns:
    True if successful, False otherwise
  """
  try:
    response = requests.get(url, timeout=30, stream=True)
    response.raise_for_status()

    total_size = int(response.headers.get('content-length', 0))

    with open(output_path, 'wb') as f:
      if total_size > 0:
        downloaded = 0
        for chunk in response.iter_content(chunk_size=8192):
          f.write(chunk)
          downloaded += len(chunk)
      else:
        f.write(response.content)

    return True

  except Exception as e:
    return False

def _center_crop_to_square(image):
    """
    Center crop an image to make it square.

    Args:
      image: PIL Image object

    Returns:
      PIL Image object cropped to square
    """
    width, height = image.size
    
    # Determine the size of the square (use the smaller dimension)
    square_size = min(width, height)
    
    # Calculate cropping coordinates (center crop)
    left = (width - square_size) // 2
    top = (height - square_size) // 2
    right = left + square_size
    bottom = top + square_size
    
    return image.crop((left, top, right, bottom))



def download_high_res_cover_art(artist: str, album: str, output_path: str, 
                                country_codes: list = None) -> bool:
  """
  Download highest resolution artwork for a given artist/album by searching multiple country stores.

  Args:
    artist: name of the artist
    album: name of the album
    output_path: Path to save the image
    country_codes: List of country codes to search (default: ['us', 'ca'])

  Returns:
    True if successful, False otherwise
  """
  if country_codes is None:
    country_codes = ['us', 'ca']
  
  best_url = None
  best_dimensions = (0, 0)
  
  for country_code in country_codes:
    artist_id = _find_artist(artist, country_code)
    if not artist_id:
      continue
    
    albums = _get_artist_albums(artist_id, country_code)
    if not albums:
      continue
    
    album_info = _find_best_album_match(albums, album)
    if not album_info:
      continue
    
    artwork_url = album_info.get('artworkUrl100')
    if not artwork_url:
      continue
    
    try:
      high_res_url = _get_highest_resolution_url(artwork_url)
    except ValueError:
      continue
    
    dimensions = _get_image_dimensions(high_res_url)
    if not dimensions:
      continue
    
    width, height = dimensions
    
    if width * height > best_dimensions[0] * best_dimensions[1]:
      best_url = high_res_url
      best_dimensions = dimensions
  
  if best_url:
    success = _download_artwork(best_url, output_path)
    return success
  
  return False

def resize_and_compress_image(input_path, output_path, size = 2000, quality = 85):
    """
    Resize and compress an image with center cropping to square.

    Args:
      input_path: Path to input image
      output_path: Path to save output image
      size: Target size (will be square: size x size)
      quality: JPEG quality (1-100)
    """
    try:
      # Open the image
      img = Image.open(input_path)

      # Convert to RGB if necessary (handles RGBA, grayscale, etc.)
      if img.mode != 'RGB':
        img = img.convert('RGB')
      
      # Center crop to square
      img = _center_crop_to_square(img)

      if img.height > size:
        # Resize to target dimensions
        img = img.resize((size, size), Image.Resampling.LANCZOS)
      
      # Save with compression
      img.save(
        output_path,
        'JPEG',
        quality=quality,
        optimize=True,  # Optimize the image for smaller file size
        progressive=True  # Save as progressive JPEG
      )

    except Exception as e:
        print(f"Error processing image: {str(e)}")

