import time
import jobs
from library import (
  load_completed_albums,
  get_albums_to_process,
  get_runnable_jobs,
  is_album_fully_completed,
  get_pending_jobs,
  count_total_songs
)

music_root = "D:\\Test-Library\\Music2"

# Configurable delay between jobs (in seconds)
JOB_DELAY_SECONDS = 1

def main():
  """Main script to process all albums with incomplete jobs."""
  
  # Load existing progress from completed_albums.txt
  print("Loading completed albums...")
  load_completed_albums()
  
  # Get all albums that need processing
  print(f"\nScanning music library at: {music_root}")
  albums_to_process = get_albums_to_process(music_root)
  
  if not albums_to_process:
    print("\n✓ All albums are fully processed! Nothing to do.")
    return
  
  # Display summary
  total_songs = count_total_songs(albums_to_process)
  print(f"\nFound {len(albums_to_process)} albums with incomplete jobs")
  print(f"Total songs to process: {total_songs}")
  print(f"Job delay: {JOB_DELAY_SECONDS}s between each job")
  print("-" * 80)
  
  # Process each album
  successful_albums = 0
  failed_albums = 0
  
  for i, album in enumerate(albums_to_process, 1):
    print(f"\n[{i}/{len(albums_to_process)}] Processing: {album.key}")
    print(f"  Path: {album.path}")
    if album.year:
      print(f"  Year: {album.year}")
    
    # Track failed jobs for this album in this run
    failed_jobs_this_run = set()
    album_had_failures = False
    first_job = True
    
    # Run all runnable jobs for this album
    while True:
      runnable = get_runnable_jobs(album.key)
      
      # Filter out jobs that failed during this run
      runnable = [job for job in runnable if job.name not in failed_jobs_this_run]
      
      if not runnable:
        break
      
      for job in runnable:
        # Add delay before running job (except for the first job)
        if not first_job and JOB_DELAY_SECONDS > 0:
          time.sleep(JOB_DELAY_SECONDS)
        first_job = False
        
        print(f"  → Running job: {job.name}")
        success = job.execute(album)
        
        if not success:
          print(f"    ✗ Job '{job.name}' failed - skipping for this run")
          failed_jobs_this_run.add(job.name)
          album_had_failures = True
        else:
          print(f"    ✓ Job '{job.name}' completed")
    
    # Check completion status
    if is_album_fully_completed(album.key):
      print(f"  ✓✓ {album.key} is FULLY COMPLETE!")
      successful_albums += 1
    else:
      pending = get_pending_jobs(album.key)
      pending_names = [job.name for job in pending]
      print(f"  ⋯ {album.key} has {len(pending)} jobs remaining: {', '.join(pending_names)}")
      if album_had_failures:
        failed_albums += 1
        print(f"    (Failed jobs this run: {', '.join(failed_jobs_this_run)})")
  
  # Final summary
  print("\n" + "=" * 80)
  print("PROCESSING COMPLETE")
  print("=" * 80)
  print(f"Total albums processed: {len(albums_to_process)}")
  print(f"Fully completed: {successful_albums}")
  print(f"Partially completed: {len(albums_to_process) - successful_albums - failed_albums}")
  print(f"Had failures: {failed_albums}")
  
  # Check if there are still albums to process
  remaining_albums = get_albums_to_process(music_root)
  if remaining_albums:
    print(f"\n{len(remaining_albums)} albums still have incomplete jobs")
    print("(Albums with failed jobs will be retried on the next run)")
  else:
    print("\n✓ All albums in the library are now fully processed!")



main()








# albums = get_albums_to_process(music_root)
# total_songs = count_total_songs(albums)

# for album in albums:
#   # Delay for API calls
#   sleep(10)

#   # Flag to track if the automation got through all of the cleanup without breaking somewhere
#   completed_album = False

#   songs = get_song_list(album.path)

#   # Cleanup all non-flac files
#   delete_non_flac_files(album.path, True)

#   # Iterate through FLAC files in the album, to check for missing metadata
#   missing_metadata = False
#   for song_path in songs:
#     # Validate song has all required metadata
#     missing_fields = validate_required_metadata(song_path)
#     if missing_fields:
#       missing_metadata = True
#       break

#   # If required grab data from metabrainz to try to fill in the gap
#   any_song_missing_metadata = False
#   if missing_metadata:
#     any_song_missing_metadata = True
#     musicbrainz_data = get_album_info_from_musicbrainz(album.artist_name, album.album_name)
#     if musicbrainz_data:
#       any_song_missing_metadata = False
#       for song_path in songs:
#         missing_fields = validate_required_metadata(song_path)
#         if missing_fields:
#           replacement_artist=None
#           replacement_album=None
#           replacement_title=None
#           replacement_year=None
#           replacement_genre=None
#           replacement_tracknumber=None
#           replacement_tracktotal=None
#           replacement_discnumber=None
#           replacement_totaldiscs=None

#           if 'title' in missing_fields:
#             print(f"Currently there is no automated way to replace a Track Title in: {song_path}")
#             any_song_missing_metadata = True
#             break
#           if 'artist' in missing_fields:
#             replacement_artist = album.artist_name
#           if 'album' in missing_fields:
#             replacement_album = album.album_name
#           if 'tracknumber' in missing_fields:
#             print(f"Currently there is no automated way to replace a Track Number in: {song_path}")
#             any_song_missing_metadata = True
#             break
#           if 'date' in missing_fields:
#             if album.year:
#               replacement_year = album.album_name
#             else:
#               replacement_year = musicbrainz_data.year
#           if 'tracktotal' in missing_fields:
#             replacement_tracktotal =  musicbrainz_data.tracktotal

#           modify_flac_metadata(song_path, artist=replacement_artist, album=replacement_album, title=replacement_title, 
#                             year=replacement_year, genre=replacement_genre, tracknumber=replacement_tracknumber, 
#                             tracktotal=replacement_tracktotal, discnumber=replacement_discnumber, totaldiscs=replacement_totaldiscs)
#       print(f"Modified Missing metedata for Metadata for: {album.artist_name} - {album.album_name}")
#       print(missing_fields)

#   if any_song_missing_metadata:
#     print(f"Could not solve missing Metadata for: {album.artist_name} - {album.album_name}")
#     continue

#   # Cleanup unwanted metadata
#   for song_path in songs:
#     clear_genre_and_album_art(song_path)

#   # Download Album Art
#   high_res_path = os.path.join(album.path, 'high-res.jpg')
#   cover_path = os.path.join(album.path, 'cover.jpg')
#   if os.path.exists(high_res_path) or download_high_res_cover_art(album.artist_name, album.album_name, high_res_path):
#     resize_and_compress_image(high_res_path, cover_path)
#     for song_path in songs:
#       embed_artwork(song_path, cover_path)
#     print(f"Completed Embedding album art for {album.artist_name} - {album.album_name}")
#   else:
#     print(f"Could not download album art for: {album.artist_name} - {album.album_name}")
#     continue





#   # Mark album as totally completed so it is not processed in future runs
#   if completed_album:
#     completed_albums.append(album.key)
#     save_completed_albums()




# # def crawl_music_library(music_root):
# #   """
# #   Crawls through a music library with Artist > Album structure.
  
# #   Args:
# #     music_root: Path to the root music folder
# #   """
# #   # Check if the music root exists
# #   if not os.path.exists(music_root):
# #     print(f"Error: Music root '{music_root}' does not exist")
# #     return
  
# #   # Iterate through artist folders
# #   for artist_name in os.listdir(music_root):
# #     artist_path = os.path.join(music_root, artist_name)

# #     # Skip if not a directory
# #     if not os.path.isdir(artist_path):
# #       continue

# #     # Iterate through album folders
# #     for album_folder in os.listdir(artist_path):
# #       album_path = os.path.join(artist_path, album_folder)

# #       # Skip if not a directory
# #       if not os.path.isdir(album_path):
# #         continue

# #       # Extract year and album name
# #       # Pattern: [Year] Album Name or just Album Name
# #       year_pattern = r'^\[(\d{4})\]\s+(.+)$'
# #       match = re.match(year_pattern, album_folder)

# #       if match:
# #         year = match.group(1)
# #         album_name = match.group(2)
# #       else:
# #         year = None
# #         album_name = album_folder

# #       data = is_album_complete(album_path)
# #       if not data[0]:
# #         print(f"Album Not Complete: {album_path}")
# #         print(data)

# #       # # Cleanup all non-flac files
# #       # delete_non_flac_files(album_path)

# #       # # Iterate through FLAC files in the album
# #       # for song_file in os.listdir(album_path):
# #       #   # Check if file has .flac extension
# #       #   if not song_file.lower().endswith('.flac'):
# #       #     continue
        
# #       #   # Create full path to the song
# #       #   song_path = os.path.join(album_path, song_file)

# #       #   #clean_flac_metadata(song_path)



# # crawl_music_library(music_root)
