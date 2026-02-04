import os
from typing import NamedTuple, Optional
import requests
import time

from mutagen.flac import FLAC

from library import get_song_list

class MusicBrainzAlbumInfo(NamedTuple):
  """Container for album information from MusicBrainz."""
  year: Optional[str]
  tracktotal: Optional[int]
  album_id: Optional[str]
  title: Optional[str]


def delete_non_flac_files(album_path: str, keep_jpg: bool = False) -> int:
  """
  Delete all files in a directory that don't have a .flac extension.
  
  Args:
    directory_path: Path to the directory to clean
    
  Returns:
    Number of files deleted
  """
  if not os.path.exists(album_path):
    print(f"Directory does not exist: {album_path}")
    return 0
  
  if not os.path.isdir(album_path):
    print(f"Path is not a directory: {album_path}")
    return 0
  
  deleted_count = 0
  
  for filename in os.listdir(album_path):
    file_path = os.path.join(album_path, filename)
    
    # Skip if it's a directory
    if os.path.isdir(file_path):
      continue
    
    # Check if file has .flac extension
    if not filename.lower().endswith('.flac') and (not keep_jpg or not filename.lower().endswith('.jpg')):
      try:
        os.remove(file_path)
        print(f"Deleted: {file_path}")
        deleted_count += 1
      except Exception as e:
        print(f"Error deleting {file_path}: {e}")
  
  return deleted_count

def analyze_flac_file_quality(album_path):
  """
  Analyzes FLAC files in a folder to extract bit depth and sample rate.
  
  Args:
    album_path: Path to the folder containing FLAC files
  
  Returns:
    True if all of the flac files are of high enough quality
  """
  songs = get_song_list(album_path)

  # Analyze each FLAC file
  all_files_valid = True
  for song_path in songs:
    try:
      # Load the FLAC file
      audio = FLAC(song_path)
      
      # Extract bit depth and sample rate
      bit_depth = audio.info.bits_per_sample
      sample_rate = audio.info.sample_rate

      if bit_depth < 16 or sample_rate < 44100:
        all_files_valid = False
    
    except Exception as e:
      return False
  
  return all_files_valid

def is_album_complete(album_path):
  """
  Checks if an album is complete by verifying no tracks are missing.
  
  Args:
    album_path: Path to the album folder
    
  Returns:
    tuple: (is_complete: bool, missing_tracks: list, total_tracks: int or None)
  """
  if not os.path.exists(album_path):
    print(f"Error: Album path '{album_path}' does not exist")
    return False, [], None
  
  track_numbers = set()
  total_tracks = None
  
  # Iterate through FLAC files in the album
  for song_file in os.listdir(album_path):
    if not song_file.lower().endswith('.flac'):
      continue
    
    song_path = os.path.join(album_path, song_file)
    
    try:
      # Load FLAC metadata
      audio = FLAC(song_path)
      
      # Get track number and total tracks
      # FLAC files typically store this as "tracknumber" and "tracktotal"
      # Format can be "3" or "3/12"
      if 'tracknumber' in audio:
        track_info = audio['tracknumber'][0]
        
        # Handle "3/12" format
        if '/' in track_info:
          track_num, total = track_info.split('/')
          track_numbers.add(int(track_num))
          if total_tracks is None:
            total_tracks = int(total)
        else:
          track_numbers.add(int(track_info))
      
      # Check for separate tracktotal field
      if 'tracktotal' in audio and total_tracks is None:
        total_tracks = int(audio['tracktotal'][0])
      
      # Alternative: check for totaltracks
      if 'totaltracks' in audio and total_tracks is None:
        total_tracks = int(audio['totaltracks'][0])
        
    except Exception as e:
      print(f"Error reading metadata from {song_path}: {e}")
      continue
  
  # If we couldn't determine total tracks, we can't verify completeness
  if total_tracks is None:
    print(f"Warning: Could not determine total tracks for album at {album_path}")
    return False, [], None
  
  # Check if all tracks from 1 to total_tracks are present
  expected_tracks = set(range(1, total_tracks + 1))
  missing_tracks = sorted(expected_tracks - track_numbers)

  is_complete = len(missing_tracks) == 0

  return is_complete, missing_tracks, total_tracks

def get_album_info_from_musicbrainz(artist_name: str, album_name: str, prefer_original: bool = True) -> Optional[MusicBrainzAlbumInfo]:
  """
  Queries MusicBrainz API for album year, track count, and track titles.
  
  Args:
    artist_name: Name of the artist
    album_name: Name of the album
    prefer_original: If True, tries to find the original release year
    
  Returns:
    AlbumInfo: NamedTuple containing year, tracktotal, album_id, and title
               Returns None if no results found or error occurs
  """
  # MusicBrainz API endpoint
  base_url = "https://musicbrainz.org/ws/2/release"
  
  # Set up headers with user agent (required by MusicBrainz)
  headers = {
    'User-Agent': 'library-cleanup/1.0 ( matt.turinski@gmail.com )'
  }
  
  # Build search query - include recordings to get track info
  query = f'artist:"{artist_name}" AND release:"{album_name}"'
  
  params = {
    'query': query,
    'fmt': 'json',
    'limit': 25,  # Get more results to find original
    'inc': 'recordings'  # Include track/recording information
  }
  
  # Retry logic with exponential backoff
  max_retries = 3
  base_delay = 2  # Start with 2 second delay
  
  for attempt in range(max_retries):
    try:
      # Make API request with timeout
      response = requests.get(
        base_url, 
        headers=headers, 
        params=params,
        timeout=30  # 30 second timeout
      )
      response.raise_for_status()
      
      data = response.json()
      
      # Check if we got any results
      if 'releases' not in data or len(data['releases']) == 0:
        print(f"No results found for '{artist_name}' - '{album_name}'")
        return None
      
      releases = data['releases']
      
      if prefer_original:
        # Filter out remasters, reissues, etc.
        original_releases = []
        
        for release in releases:
          title = release.get('title', '').lower()
          # Skip releases with remaster/reissue keywords
          skip_keywords = ['remaster', 'reissue', 'deluxe', 'anniversary', 
                          'expanded', 'special edition', 'bonus', 'limited']
          
          if not any(keyword in title for keyword in skip_keywords):
            original_releases.append(release)
        
        # If we filtered everything out, use all releases
        if not original_releases:
          original_releases = releases
        
        # Sort by date to get the earliest release
        valid_releases = [r for r in original_releases if r.get('date')]
        
        if valid_releases:
          valid_releases.sort(key=lambda x: x.get('date', '9999'))
          release = valid_releases[0]
        else:
          # No dates available, just use first result
          release = original_releases[0]
      else:
        # Just use the first result
        release = releases[0]
      
      # Extract year from date (format: YYYY-MM-DD or YYYY)
      year = None
      if 'date' in release and release['date']:
        year = release['date'].split('-')[0]
      
      # Get track count
      tracktotal = None
      if 'track-count' in release:
        tracktotal = release['track-count']
      
      # Get release ID
      album_id = release.get('id', None)
      
      result = MusicBrainzAlbumInfo(
        year=year,
        tracktotal=tracktotal,
        album_id=album_id,
        title=release.get('title', album_name)
      )
      
      # Be respectful to MusicBrainz API - rate limit
      time.sleep(1)
      
      return result
    
    except (requests.exceptions.ConnectionError, 
            requests.exceptions.Timeout,
            ConnectionResetError) as e:
      # Connection issues - retry with exponential backoff
      if attempt < max_retries - 1:
        delay = base_delay * (2 ** attempt)  # Exponential backoff: 2s, 4s, 8s
        print(f"Connection error for '{artist_name}' - '{album_name}': {e}")
        print(f"Retrying in {delay} seconds... (Attempt {attempt + 1}/{max_retries})")
        time.sleep(delay)
      else:
        print(f"Failed after {max_retries} attempts for '{artist_name}' - '{album_name}': {e}")
        return None
    
    except requests.exceptions.RequestException as e:
      print(f"Error querying MusicBrainz API: {e}")
      return None
    except Exception as e:
      print(f"Unexpected error: {e}")
      return None
  
  return None
