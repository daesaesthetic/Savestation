# Save Studio

**Save Studio** is a Windows desktop utility for organizing PS4 save files during a decrypt → edit → encrypt workflow.

The app currently watches the Windows Downloads folder for HTOS ZIP downloads, separates encrypted and decrypted packages, extracts decrypted packages into individual sessions, and provides quick access to the `SDATA000.DAT` file used by XenoKing Save Editor.

> **Important:** Save Studio is an organizer and intake tool. It does not decrypt, encrypt, modify, or import saves into a console. Keep original save packages and backups safe.

## Current features

- Watches `Downloads` for completed `saves_*.zip` and `dec_*.zip` files.
- Stores encrypted ZIPs separately from decrypted ZIPs.
- Safely extracts decrypted ZIPs into individual sessions.
- Detects `SDATA000.DAT` (and legacy `SDATA.DAT`).
- Assigns persistent identifiers such as `SAVE-0001`.
- Allows custom labels for easier save identification.
- Provides **Locate DAT**, **Copy DAT path**, and **Open session folder** actions.
- Allows deletion of an extracted session after confirmation.
- Preserves original downloads and copied source ZIPs.

## Requirements

- Windows 10 or Windows 11
- Python 3.10 or newer
- Tkinter (normally included with the standard Windows Python installer)

No third-party Python packages are currently required.

## Run it

1. Download or clone this repository.
2. Keep the `assets` folder beside `save_studio.py`.
3. Double-click `Run_Save_Studio.bat`.

You can also run it from a terminal:

```powershell
py -3 save_studio.py
```

## Where files are stored

The app creates its working folders under:

```text
Documents/
└── PS4 Save Workstation/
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

The application does not store save data inside the Git repository.

## Typical workflow

1. Export a PS4-format save from the console to USB.
2. Use HTOS `/decrypt` as usual.
3. Download the resulting `dec_*.zip` to the Windows Downloads folder.
4. Save Studio detects and extracts the decrypted package.
5. Select the session and use **Locate DAT** to find the file for XenoKing.
6. Edit the DAT file in XenoKing.
7. Use HTOS `/encrypt` with the original encrypted files and edited decrypted files.
8. Download the resulting `saves_*.zip`; Save Studio files it under `Incoming/Encrypted`.

Encryption and final USB preparation remain manual until those steps are implemented and tested.

## Safety notes

- Do not upload real save files, account identifiers, decrypted DAT files, or personal backups to this repository.
- The `.gitignore` excludes common save packages and workstation data folders as a precaution.
- Deleting a session from the app deletes only that extracted session folder. It does not delete the original download or the copied ZIP in `Incoming`.
- Keep independent backups before editing or importing saves.

## Project status

Early development / personal-use prototype. File intake and decrypted ZIP extraction have been tested with an actual HTOS decrypted package. Further features should be added incrementally and tested against copies before being used with important saves.

## Development notes

See [`docs/PROJECT_STRUCTURE.md`](docs/PROJECT_STRUCTURE.md) for the intended repository layout and [`docs/ROADMAP.md`](docs/ROADMAP.md) for planned work.

## License

No license has been selected yet. Until one is added, the repository should be treated as **all rights reserved** by default.
