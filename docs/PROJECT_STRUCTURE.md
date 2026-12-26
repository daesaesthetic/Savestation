# Project structure

The repository is intentionally small while the desktop app is a single-file Tkinter application.

```text
savestation/
├── .github/
│   └── ISSUE_TEMPLATE/
│       └── bug_report.md
├── assets/
│   └── SaveStation_Abstract_Background.png
├── docs/
│   ├── PROJECT_STRUCTURE.md
│   └── ROADMAP.md
├── .gitignore
├── README.md
├── Run_SaveStation.bat
└── savestation.py
```

## What belongs where

- `savestation.py` — the current desktop application.
- `assets/` — artwork and other non-sensitive application resources.
- `docs/` — setup instructions, project structure, and roadmap.
- `.github/` — GitHub issue templates and future project automation.
- `Run_SaveStation.bat` — Windows double-click launcher.

## What must stay out

Never commit real encrypted or decrypted save archives, DAT files, BIN files, extracted save folders, console account identifiers, or personal backups.

## When to split the code

Keep the app in one file while it remains straightforward to navigate. Split it only when a feature genuinely needs its own module. A future structure might be:

```text
savestation/
├── __init__.py
├── app.py
├── intake.py
├── archives.py
├── sessions.py
└── ui/
    ├── theme.py
    └── dialogs.py
```

Do not introduce this complexity prematurely.
