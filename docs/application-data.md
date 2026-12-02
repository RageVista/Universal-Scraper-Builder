# Application data and backups

P10.3 uses a fixed product directory named Universal Scraper Builder under Qt GenericDataLocation (on Windows normally LocalAppData). Source and packaged application use the same directory. Settings About and Data show the actual path. Executable folder is never used for normal data storage.

On first launch if the target does not exist and known legacy data folders are found, choose exactly one folder to copy, browse to another folder, start fresh, or cancel. Close older versions first. Existing folders are preserved; SQLite online backup copies databases, preferences and custom JSON templates are copied as regular files. Logs and caches excluded. No automatic merge. If both source and packaged data have diverged, choose one, and retain the other for separate access. Detection is limited to known process names and current Qt path; if no prompt appears and data is missing, close the application and use the explicit data-dir option to access your old folder. Do not delete any old folder.

```powershell
python main.py --data-dir "C:\absolute\existing-data"
.\dist\UniversalScraperBuilder\UniversalScraperBuilder.exe --data-dir "C:\absolute\existing-data"
```

An explicit path bypasses default migration and opens that directory directly (writes are possible). To inspect a backup without changing the original, first make another copy. No automatic restore over existing data. Settings Data → Create Data Backup makes a new dated folder at a chosen external destination. Backups are unencrypted and may contain sensitive URLs or executable custom rules; keep them private. Only backed-up saved data is included, not unsaved editor or runtime data. Close other instances and finish tasks first. SQLite consistency is per database, not a cross-file transaction. Open Data Folder uses the OS file manager.
