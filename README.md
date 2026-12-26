# SaveStation

**Your PS4 Save Library**

SaveStation is a simple Windows desktop app for organizing PS4-format game saves while you work through a decrypt → edit → encrypt workflow with tools such as XenoKing Save Editor.

It watches your Windows Downloads folder for HTOS ZIP files, sorts encrypted packages, safely extracts decrypted packages, and helps you find the save file you need.

> **What SaveStation does:** organize and prepare local save files. It does not decrypt or encrypt saves, edit them, or transfer them to a console.

## What it can do

- Watch Downloads for completed `saves_*.zip` and `dec_*.zip` files.
- Keep encrypted downloads separate from decrypted packages.
- Safely extract decrypted ZIPs into individual save folders.
- Find `SDATA000.DAT` (and legacy `SDATA.DAT`) for use with XenoKing.
- Give each imported save a persistent ID and editable name.
- Rename the actual extracted save folder, not just its display name.
- Organize saves into named groups.
- Attach an encrypted `saves_*.zip` to a save when you identify the matching package.
- Attach a backup file or an entire backup folder to a save; SaveStation keeps a managed copy and leaves the original untouched.
- Keep encrypted packages and backups organized under each save's named group.
- Show when a save was added and when its save file was last changed.
- Add an existing save folder manually if it was not detected automatically.
- Open a save folder or locate its save file in Explorer.
- Review all tracked files before removing a save, including associated backups, with original Downloads ZIP deletion off by default.
- Keep original downloads untouched during normal use.

## Requirements

- Windows 10 or Windows 11
- Python 3.10 or newer
- Tkinter (normally included with the standard Windows Python installer)

No third-party Python packages are required.

## Run SaveStation

1. Download or clone this repository.
2. Keep the `assets` folder beside `savestation.py`.
3. Double-click `Run_SaveStation.bat`.

Or run it from PowerShell:

```powershell
py -3 savestation.py
```

## Where your files are kept

SaveStation creates a **Save Workstation** folder beside the app files:

```text
SaveStation/
├── savestation.py
├── Run_SaveStation.bat
├── assets/
└── Save Workstation/
    ├── Incoming/
    │   ├── Encrypted/
    │   └── Decrypted ZIPs/
    ├── Decrypted/
    ├── Editing/
    ├── Ready for Encryption/
    ├── Encrypted/
    ├── Backups/
    └── Errors/
```

If the older `Documents/PS4 Save Workstation` folder exists and the new location does not, SaveStation moves the old folder into the new location on startup. It does not intentionally delete save data.

The original ZIP downloaded to Windows Downloads remains in place. SaveStation works with copies in its own folder.

## Typical workflow

1. Export a PS4-format save from your console to USB.
2. Use HTOS `/decrypt` as usual.
3. Download the resulting `dec_*.zip` to Downloads.
4. SaveStation detects the completed download and extracts a working copy.
5. Select the save and choose **Find save file** to locate the DAT file for XenoKing.
6. Edit the DAT file in XenoKing.
7. Use HTOS `/encrypt` with the original encrypted files and edited decrypted files.
8. Download the resulting `saves_*.zip`; SaveStation keeps a copy under Incoming/Encrypted.

Encryption and final USB preparation remain manual.

## File safety

- ZIP extraction checks archive integrity and rejects paths that would escape the chosen save folder.
- SaveStation does not modify files on your USB drive.
- The original Downloads ZIP is preserved during normal processing.
- Keep independent backups before editing or importing important saves.
- Do not upload real save ZIPs, DAT files, BIN files, account identifiers, or personal backups to this repository.

## Project status

SaveStation is an actively developed personal-use utility. Automatic download detection and decrypted ZIP extraction have been tested with an actual HTOS package. Save grouping, manual folder import, encrypted ZIP associations, and reviewed removal are available in the current development version. Full Windows testing of migration and deletion is still required before treating this as a stable release.

## Development notes

See [`docs/PROJECT_STRUCTURE.md`](docs/PROJECT_STRUCTURE.md) for the repository layout and [`docs/ROADMAP.md`](docs/ROADMAP.md) for planned work.

## License

No license has been selected yet. Until one is added, this repository should be treated as all rights reserved by default.
