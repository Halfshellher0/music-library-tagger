import os

from cleanup import analyze_flac_file_quality, delete_non_flac_files, get_album_info_from_musicbrainz
from coverart import download_high_res_cover_art, resize_and_compress_image
from flac import clear_genre_and_album_art, embed_artwork, modify_flac_metadata, validate_required_metadata
from library import Job, get_song_list, register_job, AlbumToProcess

from mutagen.flac import FLAC

# Wrapper function that adapts delete_non_flac_files to work with the Job system
def cleanup_album_files(album: AlbumToProcess) -> bool:
  """
  Job function to delete non-FLAC files from an album directory.
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if job completed successfully (always returns True for this job)
  """
  print(f"Cleaning up files for: {album.key}")
  deleted_count = delete_non_flac_files(album.path, keep_jpg=True)
  print(f"  Deleted {deleted_count} non-FLAC files")
  return True

# Wrapper function for quality analysis job
def check_flac_quality(album: AlbumToProcess) -> bool:
  """
  Job function to analyze FLAC file quality for an album.
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if all FLAC files meet quality requirements, False otherwise
  """
  print(f"Analyzing FLAC quality for: {album.key}")
  is_valid = analyze_flac_file_quality(album.path)
  
  if is_valid:
    print(f"  ✓ All FLAC files meet quality requirements (16-bit/44.1kHz or higher)")
  else:
    print(f"  ✗ Some FLAC files do not meet quality requirements")
  
  return is_valid

# Wrapper function for clear unwanted metadata job
def clear_unwanted_metadata(album: AlbumToProcess) -> bool:
  """
  Job function to clear unwanted metadata in all flac files.
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if all unwanted metadata was cleared
  """
  print(f"Clear Unwanted Metadata for: {album.key}")

  for song_path in get_song_list(album.path):
    clear_genre_and_album_art(song_path)

  print(f"  ✓ Completed Clearing unwanted metadata")
  return True

# Wrapper function for get album art job
def get_album_art(album: AlbumToProcess) -> bool:
  """
  Job function to download album art and embed it in all flac files.
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if album art downloaded successfully and was embedded
  """
  print(f"Downloading Album Art for: {album.key}")

  high_res_path = os.path.join(album.path, 'high-res.jpg')
  cover_path = os.path.join(album.path, 'cover.jpg')
  if os.path.exists(high_res_path) or download_high_res_cover_art(album.artist_name, album.album_name, high_res_path):
    resize_and_compress_image(high_res_path, cover_path)
    for song_path in get_song_list(album.path):
      if not embed_artwork(song_path, cover_path):
        print(f"  ✗ Could not embed album art")
        return False
    print(f"  ✓ Completed Embedding album art")
    return True
  else:
    print(f"  ✗ Could not download album art")
    return False

# Wrapper function for get album art job
def repair_missing_metadata(album: AlbumToProcess) -> bool:
  """
  Job function to repair any missing metadata on flac files.
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if missing metadata was repaired
  """
  print(f"Repairing missing metadata: {album.key}")
  songs = get_song_list(album.path)

  # Iterate through FLAC files in the album, to check for missing metadata
  missing_metadata = False
  for song_path in songs:
    # Validate song has all required metadata
    missing_fields = validate_required_metadata(song_path)
    if missing_fields:
      missing_metadata = True
      break
  if not missing_metadata:
    print(f"  ✓ No Metadata was missing")
    return True


  # If required grab data from metabrainz to try to fill in the gap
  musicbrainz_data = get_album_info_from_musicbrainz(album.artist_name, album.album_name)
  if not musicbrainz_data:
    print(f"  ✗ Could not retrieve album data from musicbrainz")
    return False

  for song_path in songs:
    missing_fields = validate_required_metadata(song_path)
    if missing_fields:
      replacement_artist=None
      replacement_album=None
      replacement_title=None
      replacement_year=None
      replacement_genre=None
      replacement_tracknumber=None
      replacement_tracktotal=None
      replacement_discnumber=None
      replacement_totaldiscs=None

      if 'title' in missing_fields:
        print(f"  ✗ Currently there is no automated way to replace a Track Title in: {song_path}")
        return False
      if 'artist' in missing_fields:
        replacement_artist = album.artist_name
      if 'album' in missing_fields:
        replacement_album = album.album_name
      if 'tracknumber' in missing_fields:
        print(f"  ✗ Currently there is no automated way to replace a Track Number in: {song_path}")
        return False
      if 'date' in missing_fields:
        if album.year:
          replacement_year = album.album_name
        else:
          replacement_year = musicbrainz_data.year
      if 'tracktotal' in missing_fields:
        replacement_tracktotal =  musicbrainz_data.tracktotal

      success = modify_flac_metadata(song_path, artist=replacement_artist, album=replacement_album, title=replacement_title,
                        year=replacement_year, genre=replacement_genre, tracknumber=replacement_tracknumber,
                        tracktotal=replacement_tracktotal, discnumber=replacement_discnumber, totaldiscs=replacement_totaldiscs)
      if not success:
        print(f"  ✗ Failed to repair metadata for: {song_path}")
        return False

  print(f"  ✓ Successfully filled missing metadata")
  return True

def rename_song_files_job(album: AlbumToProcess) -> bool:
  """
  Job function to rename FLAC files based on their metadata.
  Renames files to format: "## - Song Title.flac" for single disc
  or "D# - ## - Song Title.flac" for multi-disc albums (when TOTALDISCS > 1)
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if all files were renamed successfully, False otherwise
  """
  print(f"Renaming song files for: {album.key}")
  
  songs = get_song_list(album.path)
  
  if not songs:
    print(f"  ✗ No FLAC files found in album folder")
    return False
  
  renamed_count = 0
  failed_count = 0
  
  for song_path in songs:
    try:
      # Load the FLAC file to read metadata
      audio = FLAC(song_path)
      
      # Get track number and title from metadata
      track_number = audio.get('tracknumber', [None])[0]
      title = audio.get('title', [None])[0]
      disc_number = audio.get('discnumber', [None])[0]
      total_discs = audio.get('totaldiscs', [None])[0]
      
      if not track_number or not title:
        print(f"  ✗ Missing metadata in: {os.path.basename(song_path)}")
        failed_count += 1
        continue
      
      # Handle track numbers like "1/12" - take just the first part
      if '/' in track_number:
        track_number = track_number.split('/')[0]
      
      # Format track number with leading zero if needed
      track_num_padded = track_number.zfill(2)
      
      # Check if this is a multi-disc album (must have both fields and total > 1)
      is_multi_disc = False
      if disc_number and total_discs:
        # Handle total discs like "2/2" - take just the first part
        total_discs_value = total_discs.split('/')[0] if '/' in total_discs else total_discs
        try:
          if int(total_discs_value) > 1:
            is_multi_disc = True
        except ValueError:
          pass  # If we can't parse total_discs as int, treat as single disc
      
      # Create new filename based on disc configuration
      if is_multi_disc:
        # Handle disc numbers like "1/2" - take just the first part
        if '/' in disc_number:
          disc_number = disc_number.split('/')[0]
        
        new_filename = f"D{disc_number} - {track_num_padded} - {title}.flac"
      else:
        new_filename = f"{track_num_padded} - {title}.flac"
      
      # Sanitize filename (remove invalid characters)
      invalid_chars = '<>:"/\\|?*'
      for char in invalid_chars:
        new_filename = new_filename.replace(char, '')
      
      new_path = os.path.join(album.path, new_filename)
      
      # Skip if already named correctly
      if song_path == new_path:
        continue
      
      # Check if target file already exists
      if os.path.exists(new_path):
        print(f"  ✗ Target file already exists: {new_filename}")
        failed_count += 1
        continue
      
      # Rename the file
      os.rename(song_path, new_path)
      print(f"  → Renamed: {os.path.basename(song_path)} → {new_filename}")
      renamed_count += 1
      
    except Exception as e:
      print(f"  ✗ Error renaming {os.path.basename(song_path)}: {e}")
      failed_count += 1
  
  if failed_count > 0:
    print(f"  ⚠ Renamed {renamed_count} files, but {failed_count} failed")
    return False
  else:
    print(f"  ✓ Successfully renamed {renamed_count} files")
    return True


def rename_album_folder_job(album: AlbumToProcess) -> bool:
  """
  Job function to rename album folder based on metadata.
  Renames folder to format: "[Year] Album Name"
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if folder was renamed successfully, False otherwise
  """
  print(f"Renaming album folder for: {album.key}")
  
  songs = get_song_list(album.path)
  
  if not songs:
    print(f"  ✗ No FLAC files found in album folder")
    return False
  
  try:
    # Read metadata from the first FLAC file
    audio = FLAC(songs[0])
    
    # Get album name and year from metadata
    album_name = audio.get('album', [None])[0]
    year = audio.get('date', [None])[0]
    
    if not album_name:
      print(f"  ✗ No album name found in metadata")
      return False
    
    if not year:
      print(f"  ✗ No year/date found in metadata")
      return False
    
    # Extract just the year (in case date is in format like "2024-01-01")
    year = year.split('-')[0]
    
    # Create new folder name
    new_folder_name = f"[{year}] {album_name}"
    
    # Sanitize folder name (remove invalid characters)
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
      new_folder_name = new_folder_name.replace(char, '')
    
    # Get parent directory and create new path
    parent_dir = os.path.dirname(album.path)
    new_path = os.path.join(parent_dir, new_folder_name)
    
    # Check if already named correctly
    if album.path == new_path:
      print(f"  ✓ Folder already named correctly: {new_folder_name}")
      return True
    
    # Check if target folder already exists
    if os.path.exists(new_path):
      print(f"  ✗ Target folder already exists: {new_folder_name}")
      return False
    
    # Rename the folder
    os.rename(album.path, new_path)
    print(f"  ✓ Renamed folder: {os.path.basename(album.path)} → {new_folder_name}")
    return True
    
  except Exception as e:
    print(f"  ✗ Error renaming folder: {e}")
    return False

def check_genre_tags_job(album: AlbumToProcess) -> bool:
  """
  Job function to verify all FLAC files have at least one genre tag.
  This serves as a reminder for manual genre entry.
  
  Args:
    album: AlbumToProcess object containing album information
    
  Returns:
    True if all files have genre tags, False otherwise
  """
  print(f"Checking genre tags for: {album.key}")
  
  songs = get_song_list(album.path)
  
  if not songs:
    print(f"  ✗ No FLAC files found in album folder")
    return False
  
  missing_genre_files = []
  
  for song_path in songs:
    try:
      # Load the FLAC file to read metadata
      audio = FLAC(song_path)
      
      # Get genre tag(s)
      genre = audio.get('genre', [])
      
      # Check if genre exists and is not empty
      if not genre or (len(genre) == 1 and not genre[0].strip()):
        missing_genre_files.append(os.path.basename(song_path))
      
    except Exception as e:
      print(f"  ✗ Error reading {os.path.basename(song_path)}: {e}")
      missing_genre_files.append(os.path.basename(song_path))
  
  if missing_genre_files:
    print(f"  ✗ {len(missing_genre_files)} file(s) missing genre tags")
    print(f"  ⚠ Please add genre tags manually and run again")
    return False
  else:
    print(f"  ✓ All {len(songs)} files have genre tags")
    return True




# Create and register the job
cleanup_job = Job(
  name="cleanup_files",
  function=cleanup_album_files,
  dependencies=[]  # No dependencies
)
register_job(cleanup_job)

# Create and register the quality analysis job
quality_job = Job(
  name="analyze_flac_quality",
  function=check_flac_quality,
  dependencies=["cleanup_files"]  # Depends on cleanup_files
)
register_job(quality_job)

# Create and register the clear unwanted metadata
clear_unwanted_metadata_job = Job(
  name="clear_unwanted_metadata",
  function=clear_unwanted_metadata,
  dependencies=["analyze_flac_quality"]  # Depends on cleanup_files
)
register_job(clear_unwanted_metadata_job)

# Create and register the download album Art
album_art_job = Job(
  name="get_album_art",
  function=get_album_art,
  dependencies=["clear_unwanted_metadata"]  # Depends on cleanup_files
)
register_job(album_art_job)

# Create and register the download album Art
repair_missing_metadata_job = Job(
  name="repair_missing_metadata",
  function=repair_missing_metadata,
  dependencies=["clear_unwanted_metadata"]  # Depends on cleanup_files
)
register_job(repair_missing_metadata_job)

# Create and register the song file renaming job
rename_songs_job = Job(
  name="rename_song_files",
  function=rename_song_files_job,
  dependencies=["repair_missing_metadata"]
)
register_job(rename_songs_job)


# Create and register the album folder renaming job
rename_folder_job = Job(
  name="rename_album_folder",
  function=rename_album_folder_job,
  dependencies=["rename_song_files"]  # Must rename songs first
)
register_job(rename_folder_job)

# Create and register the genre check job
check_genre_job = Job(
  name="check_genre_tags",
  function=check_genre_tags_job,
  dependencies=["clear_unwanted_metadata"]  # No dependencies - can run anytime
)

register_job(check_genre_job)