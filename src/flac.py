import os
import re
from mutagen.flac import FLAC, Picture
from PIL import Image

def validate_required_metadata(song_path):
  """
  Validate that a FLAC file has all required metadata fields.
  Prints a warning if any required fields are missing.
  
  Args:
    song_path: Path to the FLAC file

  Returns:
    missing fields
  """
  try:
    # Load the FLAC file
    audio = FLAC(song_path)
    
    # Validate required fields
    required_fields = {
      'title': 'Title (song name)',
      'artist': 'Artist',
      'album': 'Album',
      'tracknumber': 'Track Number',
      'date': 'Year',
      'tracktotal': 'Track Total',
    }
    
    missing_fields = []
    
    for key, display_name in required_fields.items():
      if key not in audio or not audio[key] or not audio[key][0].strip():
        missing_fields.append(key)
    
    # If any required fields are missing, print the file path and missing fields
    if missing_fields:
      return missing_fields
  except Exception as e:
    print(f"Error processing {song_path}: {e}")
    return missing_fields
  return None

def clear_genre_and_album_art(song_path):
  """
  Remove genre tags, replay gain tags, and cover art from a FLAC file.
  Also cleans up the year field if it contains a full date.
  
  Args:
    song_path: Path to the FLAC file
  """
  try:
    # Load the FLAC file
    audio = FLAC(song_path)
    
    # Track if we made any changes
    modified = False
    
    # Remove genre tags (genre can be stored under different keys)
    genre_keys = ['genre', 'GENRE']
    for key in genre_keys:
      if key in audio:
        del audio[key]
        modified = True
    
    # Remove genre tags (genre can be stored under different keys)
    genre_keys = ['year', 'YEAR']
    for key in genre_keys:
      if key in audio:
        del audio[key]
        modified = True

    # Remove replay gain tags (both track and album)
    replay_gain_keys = [
      'replaygain_track_gain',
      'replaygain_track_peak',
      'replaygain_album_gain',
      'replaygain_album_peak',
      'REPLAYGAIN_TRACK_GAIN',
      'REPLAYGAIN_TRACK_PEAK',
      'REPLAYGAIN_ALBUM_GAIN',
      'REPLAYGAIN_ALBUM_PEAK'
    ]
    
    for key in replay_gain_keys:
      if key in audio:
        del audio[key]
        modified = True

    # Remove cover art (pictures)
    if audio.pictures:
      audio.clear_pictures()
      modified = True
    
    # Save changes if any were made
    if modified:
      audio.save()
    
    # Clean up the Year field if it contains a full date
    if 'date' in audio and audio['date']:
      date_value = audio['date'][0]
      # Extract just the year (first 4 digits)
      year_match = re.match(r'(\d{4})', date_value)
      if year_match:
        year = year_match.group(1)
        # Only update if it's different (i.e., was a full date)
        if date_value != year:
          audio['date'] = [year]
          audio.save()
  
  except Exception as e:
    print(f"Error processing {song_path}: {e}")

def modify_flac_metadata(song_path, artist=None, album=None, title=None, 
                        year=None, genre=None, tracknumber=None, 
                        tracktotal=None, discnumber=None, totaldiscs=None):
  """
  Modifies FLAC metadata fields using mutagen.
  
  Args:
    song_path: Path to the FLAC file (required)
    artist: Artist name (optional)
    album: Album name (optional)
    title: Track title (optional)
    year: Release year (optional)
    genre: Genre or list of genres (optional)
    tracknumber: Track number (optional)
    tracktotal: Total number of tracks (optional)
    discnumber: Disc number (optional)
    totaldiscs: Total number of discs (optional)
    
  Returns:
    bool: True if successful, False otherwise
  """
  try:
    # Check if file exists
    if not os.path.exists(song_path):
      print(f"Error: File '{song_path}' does not exist")
      return False
    
    # Check if it's a FLAC file
    if not song_path.lower().endswith('.flac'):
      print(f"Error: File '{song_path}' is not a FLAC file")
      return False
    
    # Load the FLAC file
    audio = FLAC(song_path)
    
    # Update artist
    if artist is not None:
      audio['artist'] = artist
    
    # Update album
    if album is not None:
      audio['album'] = album
    
    # Update title
    if title is not None:
      audio['title'] = title
    
    # Update year/date
    if year is not None:
      audio['date'] = str(year)
    
    # Update genre (can be a list or single string)
    if genre is not None:
      if isinstance(genre, list):
        audio['genre'] = genre
      else:
        audio['genre'] = [genre]
    
    # Update track number
    if tracknumber is not None:
      audio['tracknumber'] = str(tracknumber)
    
    # Update track total
    if tracktotal is not None:
      audio['tracktotal'] = str(tracktotal)
    
    # Update disc number
    if discnumber is not None:
      audio['discnumber'] = str(discnumber)
    
    # Update total discs
    if totaldiscs is not None:
      audio['totaldiscs'] = str(totaldiscs)
    
    # Save changes
    audio.save()
    
    return True
    
  except Exception as e:
    print(f"Error modifying metadata for {song_path}: {e}")
    return False

def embed_artwork(flac_path, image_path):
  """
  Embed album artwork into a FLAC file.

  Args:
    flac_path: Path to the FLAC file
    image_path: Path to the image file (jpg, png, etc.)

  Returns:
      True if successful, False otherwise
  """
  try:
    # Check if files exist
    if not os.path.exists(flac_path):
      return False

    if not os.path.exists(image_path):
      return False

    # Load the FLAC file
    audio = FLAC(flac_path)

    # Check if artwork already exists
    if audio.pictures:
      audio.clear_pictures()

    # Read the image file
    with open(image_path, 'rb') as img_file:
        image_data = img_file.read()

    # Get image file size and type
    image_ext = os.path.splitext(image_path)[1].lower()
    
    # Determine MIME type
    mime_types = {
      '.jpg': 'image/jpeg',
      '.jpeg': 'image/jpeg',
      '.png': 'image/png',
      '.gif': 'image/gif',
      '.bmp': 'image/bmp',
      '.tif': 'image/tiff',
      '.tiff': 'image/tiff'
    }
    
    mime_type = mime_types.get(image_ext, 'image/jpeg')

    # Try to get image dimensions
    img = Image.open(image_path)
    width, height = img.size

    # Create a Picture object
    picture = Picture()
    picture.type = 3  # 3 = front cover, see ID3 APIC frame specification
    picture.mime = mime_type
    picture.desc = 'Cover'
    picture.data = image_data
    
    # If we have image dimensions, add them
    try:
      picture.width = width
      picture.height = height
      picture.depth = 24  # color depth (24-bit for RGB)
    except NameError:
      # Dimensions not available, that's okay
      pass
    
    # Add the picture to the FLAC file
    audio.add_picture(picture)

    # Save the file
    audio.save(flac_path)

    return True

  except Exception as e:
    return False
