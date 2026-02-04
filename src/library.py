from typing import List, Callable, Dict, Set, Optional, NamedTuple
import json
import os
import re

# Global variables
completed_jobs: Dict[str, Set[str]] = {}  # album -> set of completed job names
all_jobs: List['Job'] = []  # List of all defined jobs


class AlbumToProcess(NamedTuple):
  key: str
  path: str
  artist_name: str
  album_name: str
  year: Optional[str]


class Job:
  """Represents a job that can be executed on an album."""
  
  def __init__(self, 
               name: str, 
               function: Callable[[AlbumToProcess], bool],
               dependencies: Optional[List[str]] = None):
    """
    Initialize a Job.
    
    Args:
      name: Unique identifier for this job
      function: Function that takes AlbumToProcess and returns True if successful
      dependencies: List of job names that must complete before this job
    """
    self.name = name
    self.function = function
    self.dependencies = dependencies or []

  def can_run(self, album_key: str) -> bool:
    """Check if this job can run for the given album."""
    # Check if job is already completed
    if self.is_completed(album_key):
      return False
      
    # Check if all dependencies are met
    for dep in self.dependencies:
      if dep not in completed_jobs.get(album_key, set()):
        return False
        
    return True
  
  def is_completed(self, album_key: str) -> bool:
    """Check if this job has been completed for the given album."""
    return self.name in completed_jobs.get(album_key, set())
  
  def execute(self, album: AlbumToProcess) -> bool:
    """
    Execute this job for the given album.
    
    Returns:
      True if job completed successfully, False otherwise
    """
    if not self.can_run(album.key):
      return False
      
    try:
      success = self.function(album)
      if success:
        mark_job_completed(album.key, self.name)
      return success
    except Exception as e:
      print(f"Error executing job '{self.name}' for album '{album.key}': {e}")
      return False


def load_completed_albums():
  """Load completed jobs from completed_albums.txt into the global dict."""
  global completed_jobs
  try:
    with open('completed_albums.txt', 'r') as f:
      completed_jobs = json.load(f)
      # Convert lists back to sets
      completed_jobs = {album: set(jobs) for album, jobs in completed_jobs.items()}
  except FileNotFoundError:
    # If file doesn't exist, start with empty dict
    completed_jobs = {}
  except json.JSONDecodeError:
    # Handle old format or corrupted file
    print("Warning: Could not parse completed_albums.txt, starting fresh")
    completed_jobs = {}


def save_completed_albums():
  """Save the completed jobs dict to completed_albums.txt."""
  with open('completed_albums.txt', 'w') as f:
    # Convert sets to lists for JSON serialization
    serializable = {album: list(jobs) for album, jobs in completed_jobs.items()}
    json.dump(serializable, f, indent=2)


def mark_job_completed(album_key: str, job_name: str):
  """Mark a specific job as completed for an album."""
  if album_key not in completed_jobs:
    completed_jobs[album_key] = set()
  completed_jobs[album_key].add(job_name)
  save_completed_albums()


def is_job_completed(album_key: str, job_name: str) -> bool:
  """Check if a specific job is completed for an album."""
  return job_name in completed_jobs.get(album_key, set())


def is_album_fully_completed(album_key: str) -> bool:
  """Check if all jobs have been completed for an album."""
  if not all_jobs:
    return False
  
  album_jobs = completed_jobs.get(album_key, set())
  required_jobs = {job.name for job in all_jobs}
  return required_jobs.issubset(album_jobs)


def get_pending_jobs(album_key: str) -> List[Job]:
  """Get list of jobs that haven't been completed for an album."""
  album_jobs = completed_jobs.get(album_key, set())
  return [job for job in all_jobs if job.name not in album_jobs]


def get_runnable_jobs(album_key: str) -> List[Job]:
  """Get list of jobs that can currently run for an album."""
  return [job for job in all_jobs if job.can_run(album_key)]


def get_completed_job_names(album_key: str) -> Set[str]:
  """Get set of completed job names for an album."""
  return completed_jobs.get(album_key, set()).copy()


def register_job(job: Job):
  """Register a job in the global jobs list."""
  global all_jobs
  # Check for duplicate job names
  if any(j.name == job.name for j in all_jobs):
    raise ValueError(f"Job with name '{job.name}' already exists")
  all_jobs.append(job)


def get_albums_to_process(music_root: str) -> List[AlbumToProcess]:
  """
  Crawl through music directory and return albums that have pending jobs.
  
  Args:
    music_root: Path to the root music folder
    
  Returns:
    List of AlbumToProcess objects for albums with incomplete jobs
  """
  albums = []

  # Check if the music root exists
  if not os.path.exists(music_root):
    print(f"Error: Music root '{music_root}' does not exist")
    return []
  
  # Iterate through artist folders
  for artist_name in os.listdir(music_root):
    artist_path = os.path.join(music_root, artist_name)

    # Skip if not a directory
    if not os.path.isdir(artist_path):
      continue

    # Iterate through album folders
    for album_folder in os.listdir(artist_path):
      album_path = os.path.join(artist_path, album_folder)
      
      # Skip if not a directory
      if not os.path.isdir(album_path):
        continue
      
      # Extract year and album name
      # Pattern: [Year] Album Name or just Album Name
      year_pattern = r'^\[(\d{4})\]\s+(.+)$'
      match = re.match(year_pattern, album_folder)

      if match:
        year = match.group(1)
        album_name = match.group(2)
      else:
        year = None
        album_name = album_folder

      album_key = f"{artist_name} - {album_name}"
      
      # Only include albums that are not fully completed
      if not is_album_fully_completed(album_key):
        albums.append(AlbumToProcess(album_key, album_path, artist_name, album_name, year))

  return albums


def get_song_list(album_path: str) -> List[str]:
  """
  Get list of .flac files in an album directory.
  
  Args:
    album_path: Path to the album folder
    
  Returns:
    List of full paths to .flac files
  """
  song_paths = []
  
  if not os.path.exists(album_path):
    return song_paths
    
  for song_file in os.listdir(album_path):
    if not song_file.lower().endswith('.flac'):
      continue
    song_path = os.path.join(album_path, song_file)
    song_paths.append(song_path)
  
  return song_paths


def count_total_songs(albums: List[AlbumToProcess]) -> int:
  """
  Count the total number of .flac files across all albums.
  
  Args:
    albums: List of AlbumToProcess objects
    
  Returns:
    Total count of .flac files
  """
  total_songs = 0
  
  for album in albums:
    songs = get_song_list(album.path)
    total_songs += len(songs)

  return total_songs


# Example usage:
if __name__ == "__main__":
  # Define some example jobs
  def fetch_metadata(album: AlbumToProcess) -> bool:
    print(f"Fetching metadata for {album.key}")
    # Your actual logic here
    return True
  
  def normalize_tags(album: AlbumToProcess) -> bool:
    print(f"Normalizing tags for {album.key}")
    # Your actual logic here
    return True
  
  def download_artwork(album: AlbumToProcess) -> bool:
    print(f"Downloading artwork for {album.key}")
    # Your actual logic here
    return True
  
  # Register jobs
  register_job(Job("fetch_metadata", fetch_metadata))
  register_job(Job("normalize_tags", normalize_tags, dependencies=["fetch_metadata"]))
  register_job(Job("download_artwork", download_artwork, dependencies=["fetch_metadata"]))
  
  # Load existing progress
  load_completed_albums()
  
  # Get albums that need processing
  music_root = "/path/to/your/music"
  albums_to_process = get_albums_to_process(music_root)
  
  print(f"Found {len(albums_to_process)} albums to process")
  print(f"Total songs to process: {count_total_songs(albums_to_process)}")
  
  # Process each album
  for album in albums_to_process:
    print(f"\nProcessing: {album.key}")
    
    # Run all runnable jobs for this album
    while True:
      runnable = get_runnable_jobs(album.key)
      if not runnable:
        break
      
      for job in runnable:
        print(f"  Running {job.name}")
        job.execute(album)
    
    # Check completion status
    if is_album_fully_completed(album.key):
      print(f"  ✓ {album.key} is fully complete!")
    else:
      pending = get_pending_jobs(album.key)
      print(f"  ⋯ {album.key} still has {len(pending)} jobs pending")