# SaveStation roadmap

A working list of planned improvements. Items are added and completed incrementally.

## Implemented

- [x] Monitor Downloads for HTOS encrypted and decrypted ZIP patterns.
- [x] Separate encrypted and decrypted packages.
- [x] Safely extract decrypted ZIPs.
- [x] Detect `SDATA000.DAT` and legacy `SDATA.DAT`.
- [x] Locate DAT file in File Explorer.
- [x] Copy DAT file path.
- [x] Assign persistent save IDs and editable labels.
- [x] Delete an extracted session with confirmation.
- [x] Dark graphite / antique-gold interface and abstract background.

## Next improvements

- [ ] Improve save identification using available metadata, beyond CUSA title ID.
- [ ] Add duplicate detection and clearer session history.
- [x] Attach backup files or folders to individual saves and include them in group changes and reviewed removal.
- [ ] Add an editing-state workflow and backup handling.
- [ ] Add a guided checklist for preparing files for HTOS `/encrypt`.
- [ ] Validate encrypted output ZIPs without writing to USB.
- [ ] Add automated tests for ZIP classification and safe extraction.
- [ ] Display app version and provide a simple update process.

## Later, after workflow verification

- [ ] Optional XenoKing launch integration.
- [ ] Guided preparation of files for HTOS `/encrypt`.
- [ ] Package as a standalone Windows executable.

## Safety gate

Do not automate writing to USB or replacing console save files until the exact PS4 folder structure, account ID handling, and import behavior have been validated using disposable test saves.
