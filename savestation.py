import os
import re
import sys
import time
import shutil
import zipfile
import threading
import subprocess
import json
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

APP_NAME = "SAVESTATION"
APP_SUBTITLE = "YOUR PS4 SAVE LIBRARY"
DOWNLOADS = Path.home() / "Downloads"
APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR / "Save Workstation"
LEGACY_ROOT = Path.home() / "Documents" / "PS4 Save Workstation"
POLL_SECONDS = 3
STABLE_CHECKS = 3
STABLE_INTERVAL = 1.0

FOLDERS = [
    "Incoming/Encrypted", "Incoming/Decrypted ZIPs", "Decrypted",
    "Editing", "Ready for Encryption", "Encrypted", "Backups", "Errors"
]

C = {
    "bg": "#101113", "panel": "#191B1F", "panel2": "#22252A",
    "panel3": "#2B2F35", "gold": "#C49A52", "gold2": "#E0B96F",
    "ivory": "#E7E4DE", "muted": "#A6A6A3", "muted2": "#74777B",
    "line": "#3B3E43", "green": "#8FB69A", "red": "#C77D78",
    "blue": "#9BB8D0"
}

def prepare_storage():
    if not ROOT.exists() and LEGACY_ROOT.exists():
        try:
            shutil.move(str(LEGACY_ROOT), str(ROOT))
        except OSError:
            shutil.copytree(LEGACY_ROOT, ROOT, dirs_exist_ok=True)
    ROOT.mkdir(parents=True, exist_ok=True)

def enable_windows_dpi_awareness():
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

def safe_extract(zip_path: Path, destination: Path):
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad:
            raise ValueError(f"Workstation integrity check failed at: {bad}")
        for info in zf.infolist():
            target = (destination / info.filename).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"Unsafe ZIP path rejected: {info.filename}")
        zf.extractall(destination)

def find_dat(folder: Path):
    preferred = list(folder.rglob("SDATA000.DAT"))
    if preferred:
        return preferred[0]
    legacy = list(folder.rglob("SDATA.DAT"))
    return legacy[0] if legacy else None

def wait_until_stable(path: Path):
    last_size = -1
    stable = 0
    for _ in range(30):
        try:
            size = path.stat().st_size
        except OSError:
            return False
        if size > 0 and size == last_size:
            stable += 1
            if stable >= STABLE_CHECKS:
                return True
        else:
            stable = 0
        last_size = size
        time.sleep(STABLE_INTERVAL)
    return False

class Workstation:
    def __init__(self, root):
        self.root = root
        for name in FOLDERS:
            (root / name).mkdir(parents=True, exist_ok=True)
        self.processed = set()
        self.sessions = []
        self.next_save_number = 1
        self.running = False
        self.thread = None
        self.lock = threading.Lock()

    def process_zip(self, source: Path):
        key = (str(source.resolve()).lower(), source.stat().st_size, source.stat().st_mtime_ns)
        with self.lock:
            if key in self.processed:
                return None
            self.processed.add(key)

        name = source.name
        if name.lower().startswith("saves_"):
            dest = unique_path(self.root / "Incoming" / "Encrypted" / name)
            shutil.copy2(source, dest)
            return ("encrypted", name, None, None, dest, source)

        if not name.lower().startswith("dec_"):
            return None

        zip_copy = unique_path(self.root / "Incoming" / "Decrypted ZIPs" / name)
        shutil.copy2(source, zip_copy)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", source.stem)[:48]
        session = self.root / "Decrypted" / f"{stamp}_{stem}"
        session.mkdir(parents=True, exist_ok=False)
        try:
            safe_extract(zip_copy, session)
            dat = find_dat(session)
            if dat:
                return ("decrypted", name, session, dat, zip_copy, source)
            return ("missing_dat", name, session, None, zip_copy, source)
        except Exception:
            shutil.rmtree(session, ignore_errors=True)
            raise

def unique_path(path: Path):
    if not path.exists():
        return path
    for i in range(2, 10000):
        candidate = path.with_name(f"{path.stem}_{i}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise RuntimeError("Could not create a unique filename.")

class App:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} — Your PS4 Save Library")
        self._apply_app_icon()
        try:
            self.root.tk.call("tk", "scaling", max(1.0, self.root.winfo_fpixels("1i") / 72.0))
        except Exception:
            pass
        self.root.geometry("1120x760")
        self.root.minsize(920, 650)
        self.root.configure(bg=C["bg"])
        self.ws = Workstation(ROOT)
        self.session_rows = []
        self.startup_keys = set()
        for existing in DOWNLOADS.glob("*.zip"):
            if existing.name.lower().startswith(("saves_", "dec_")):
                try:
                    self.startup_keys.add((str(existing.resolve()).lower(), existing.stat().st_size, existing.stat().st_mtime_ns))
                except OSError:
                    pass
        self._bg_photo = None
        self.header_photo = None
        self._build_style()
        self._build_ui()
        self._load_existing_sessions()
        self.log("SaveStation initialized. Downloads folder is being used as the intake location.")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _apply_app_icon(self):
        icon_data = Path(__file__).parent / "assets" / "SaveStation.png.b64"
        try:
            encoded = icon_data.read_text(encoding="ascii").strip()
            self._app_icon = tk.PhotoImage(data=encoded)
            self.root.iconphoto(True, self._app_icon)
        except Exception:
            pass

    def _build_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=C["panel"], fieldbackground=C["panel"],
                        foreground=C["ivory"], rowheight=30, borderwidth=0,
                        font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=C["panel2"], foreground=C["gold2"],
                        relief="flat", font=("Segoe UI Semibold", 9))
        style.map("Treeview", background=[("selected", "#35475A")],
                  foreground=[("selected", C["ivory"])])

    def _panel(self, parent, **kwargs):
        return tk.Frame(parent, bg=C["panel"], highlightbackground=C["line"],
                        highlightthickness=1, **kwargs)

    def _button(self, parent, label, command, primary=False, width=None):
        bg = C["gold"] if primary else C["panel3"]
        fg = "#17202A" if primary else C["ivory"]
        b = tk.Button(parent, text=label, command=command, bg=bg, fg=fg,
                      activebackground=C["gold2"], activeforeground="#17202A",
                      relief="flat", bd=0, padx=14, pady=9,
                      font=("Segoe UI Semibold", 9), cursor="hand2",
                      width=width)
        return b

    def _build_ui(self):
        # Layered canvas gives the app a bespoke architectural atmosphere.
        self.canvas = tk.Canvas(self.root, bg=C["bg"], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._draw_backdrop)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        self.content = tk.Frame(self.canvas, bg=C["bg"])
        self.canvas_window = self.canvas.create_window(0, 0, anchor="nw", window=self.content)
        self.content.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

        header = tk.Frame(self.content, bg=C["bg"], height=112)
        header.pack(fill="x", padx=30, pady=(18, 14))
        header.pack_propagate(False)
        art = tk.Canvas(header, height=112, bg="#111111", highlightthickness=0)
        art.pack(fill="both", expand=True)
        art.bind("<Configure>", lambda e: self._draw_header(art, e.width, e.height))
        self.header_art = art
        self.header_title = art.create_text(28, 39, anchor="w", text=APP_NAME,
                 fill=C["ivory"], font=("Segoe UI", 23, "bold"))
        self.header_subtitle = art.create_text(30, 73, anchor="w", text="PS4 SAVE WORKSTATION  /  FILE MANAGEMENT",
                 fill=C["gold2"], font=("Segoe UI", 9, "bold"))
        self.status = art.create_text(0, 56, anchor="e", text="●  MONITORING STOPPED",
                 fill=C["muted"], font=("Segoe UI", 9, "bold"))
        self._draw_header(art, 1060, 112)

        top = self._panel(self.content)
        top.pack(fill="x", padx=30, pady=(0, 14))
        tk.Label(top, text="DOWNLOADS", bg=C["panel"], fg=C["gold"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=18, pady=(14, 4))
        tk.Label(top, text="Completed HTOS downloads are sorted automatically from your Downloads folder.",
                 bg=C["panel"], fg=C["ivory"], font=("Segoe UI", 10)).pack(anchor="w", padx=18)
        controls = tk.Frame(top, bg=C["panel"])
        controls.pack(fill="x", padx=18, pady=(12, 14))
        button_row = tk.Frame(controls, bg=C["panel"])
        button_row.pack(fill="x")
        utility_row = tk.Frame(controls, bg=C["panel"])
        utility_row.pack(fill="x", pady=(7, 0))
        self.start_btn = self._button(button_row, "Start monitoring", self.start, True)
        self.start_btn.pack(side="left")
        self.stop_btn = self._button(button_row, "Stop", self.stop)
        self.stop_btn.pack(side="left", padx=(8, 0))
        self._button(button_row, "Open workstation folder", self.open_root).pack(side="left", padx=(8, 0))
        self._button(utility_row, "Find existing downloads", self.process_existing).pack(side="left")
        self._button(utility_row, "Add existing folder", self.import_folder).pack(side="left", padx=(8, 0))
        self.intake_note = tk.Label(controls, text=f"Downloads location: {DOWNLOADS}",
                                    bg=C["panel"], fg=C["muted"], font=("Segoe UI", 8))
        self.intake_note.pack(anchor="w", pady=(9, 0))

        middle = tk.Frame(self.content, bg=C["bg"])
        middle.pack(fill="both", expand=True, padx=30)
        left = self._panel(middle)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right = self._panel(middle, width=300)
        right.pack(side="right", fill="y", padx=(8, 0))
        right.pack_propagate(False)

        tk.Label(left, text="YOUR SAVES", bg=C["panel"], fg=C["gold"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(14, 8))
        cols = ("identifier", "label", "status", "session")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("identifier", text="SAVE ID")
        self.tree.heading("label", text="CUSTOM LABEL")
        self.tree.heading("status", text="STATUS")
        self.tree.heading("session", text="SESSION")
        self.tree.column("identifier", width=105, anchor="w")
        self.tree.column("label", width=210, anchor="w")
        self.tree.column("status", width=85, anchor="center")
        self.tree.column("session", width=180, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        actions = tk.Frame(left, bg=C["panel"])
        actions.pack(fill="x", padx=14, pady=(2, 14))
        file_actions = tk.Frame(actions, bg=C["panel"])
        file_actions.pack(fill="x", pady=(0, 7))
        manage_actions = tk.Frame(actions, bg=C["panel"])
        manage_actions.pack(fill="x")
        for column in range(3):
            file_actions.grid_columnconfigure(column, weight=1, uniform="file-actions")
        for column in range(3):
            manage_actions.grid_columnconfigure(column, weight=1, uniform="manage-actions")
        self._button(file_actions, "Find save file", self.locate_selected, True).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self._button(file_actions, "Copy file path", self.copy_selected).grid(row=0, column=1, sticky="ew", padx=5)
        self._button(file_actions, "Open save folder", self.open_session).grid(row=0, column=2, sticky="ew", padx=(5, 0))
        self._button(manage_actions, "Rename save", self.rename_selected).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self._button(manage_actions, "Change group", self.change_group).grid(row=0, column=1, sticky="ew", padx=5)
        self._button(manage_actions, "Remove save", self.delete_selected).grid(row=0, column=2, sticky="ew", padx=(5, 0))
        self._button(manage_actions, "Attach encrypted ZIP", self.attach_encrypted).grid(row=1, column=0, sticky="ew", padx=(0, 5), pady=(7, 0))
        self._button(manage_actions, "Attach backup", self.attach_backup).grid(row=1, column=1, sticky="ew", padx=5, pady=(7, 0))

        tk.Label(right, text="SAVE DETAILS", bg=C["panel"], fg=C["gold"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(14, 8))
        self.detail_name = tk.Label(right, text="No session selected", bg=C["panel"],
                                    fg=C["ivory"], font=("Segoe UI Semibold", 10),
                                    wraplength=255, justify="left")
        self.detail_name.pack(anchor="w", padx=16, pady=(4, 8))
        self.detail_path = tk.Label(right, text="Select a save to see its details.",
                                    bg=C["panel"], fg=C["muted"], font=("Segoe UI", 8),
                                    wraplength=255, justify="left")
        self.detail_path.pack(anchor="w", padx=16)
        tk.Frame(right, bg=C["line"], height=1).pack(fill="x", padx=16, pady=16)
        tk.Label(right, text="FILE TYPES", bg=C["panel"], fg=C["gold"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(0, 8))
        for line, color in [
            ("saves_*.zip  →  encrypted package", C["blue"]),
            ("dec_*.zip  →  decrypted package", C["green"]),
            ("SDATA000.DAT  →  open in XenoKing", C["ivory"]),
        ]:
            tk.Label(right, text=line, bg=C["panel"], fg=color, font=("Consolas", 8),
                     wraplength=255, justify="left").pack(anchor="w", padx=16, pady=4)
        tk.Label(right, text="Original downloads are preserved. The app does not alter USB saves or encrypt files.",
                 bg=C["panel"], fg=C["muted"], font=("Segoe UI", 8),
                 wraplength=255, justify="left").pack(anchor="w", padx=16, pady=(18, 10))

        log_panel = self._panel(self.content)
        log_panel.pack(fill="x", padx=30, pady=14)
        tk.Label(log_panel, text="ACTIVITY", bg=C["panel"], fg=C["gold"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(10, 4))
        self.log_box = tk.Text(log_panel, height=5, bg="#111A25", fg=C["muted"],
                               insertbackground=C["gold"], relief="flat",
                               font=("Consolas", 8), wrap="word")
        self.log_box.pack(fill="x", padx=14, pady=(0, 12))
        self.log_box.configure(state="disabled")

        footer = tk.Label(self.content, text="SAVESTATION  •  LOCAL FILES ONLY  •  ORIGINALS PRESERVED",
                          bg=C["bg"], fg=C["muted2"], font=("Segoe UI", 8))
        footer.pack(pady=(0, 18))

    def _draw_header(self, canvas, width, height):
        art_path = Path(__file__).parent / "assets" / "SaveStation_Abstract_Background.png"
        if art_path.exists():
            try:
                if self.header_photo is None:
                    self.header_photo = tk.PhotoImage(file=str(art_path))
                canvas.delete("header-art")
                canvas.create_image(0, 0, image=self.header_photo, anchor="nw", tags="header-art")
                canvas.tag_lower("header-art")
            except Exception:
                pass
        canvas.coords(self.status, max(20, width - 28), height // 2)

    def _on_mousewheel(self, event):
        try:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass

    def _draw_backdrop(self, event=None):
        self.canvas.delete("backdrop")
        w = max(self.canvas.winfo_width(), 920)
        h = max(self.canvas.winfo_height(), 650)
        self.canvas.create_rectangle(0, 0, w, h, fill=C["bg"], outline="", tags="backdrop")
        # Subtle technical linework; the abstract faceted artwork lives in the header strip.
        for x in (18, w-18):
            self.canvas.create_line(x, 0, x, h, fill="#24272B", width=1, tags="backdrop")
        self.canvas.create_line(0, h-45, w, h-45, fill="#34302A", width=1, tags="backdrop")
        self.canvas.tag_lower("backdrop")
        self.canvas.coords(self.canvas_window, 0, 0)
        self.canvas.itemconfigure(self.canvas_window, width=w)

    def log(self, message):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{stamp}] {message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def start(self):
        if self.ws.running:
            return
        # Existing matching downloads are left untouched unless the user chooses
        # "Process existing ZIPs". Only files arriving after Start are automatic.
        self.ws.running = True
        self.header_art.itemconfigure(self.status, text="●  MONITORING ACTIVE", fill=C["green"])
        self.start_btn.configure(state="disabled")
        self.log("Monitoring started. New completed saves_*.zip and dec_*.zip downloads will be detected.")
        self.ws.thread = threading.Thread(target=self.monitor_loop, daemon=True)
        self.ws.thread.start()

    def stop(self):
        self.ws.running = False
        self.header_art.itemconfigure(self.status, text="●  MONITORING STOPPED", fill=C["muted"])
        self.start_btn.configure(state="normal")
        self.log("Monitoring stopped.")

    def monitor_loop(self):
        while self.ws.running:
            try:
                for p in DOWNLOADS.iterdir():
                    if not p.is_file():
                        continue
                    low = p.name.lower()
                    if not (low.startswith("saves_") or low.startswith("dec_")) or p.suffix.lower() != ".zip":
                        continue
                    if any(Path(str(p) + suffix).exists() for suffix in (".crdownload", ".part", ".tmp")):
                        continue
                    key = (str(p.resolve()).lower(), p.stat().st_size, p.stat().st_mtime_ns)
                    if key in self.startup_keys or key in self.ws.processed:
                        continue
                    if wait_until_stable(p):
                        try:
                            result = self.ws.process_zip(p)
                            if result:
                                self.root.after(0, self.handle_result, result)
                        except Exception as e:
                            self.root.after(0, self.log, f"ERROR processing {p.name}: {e}")
            except Exception as e:
                self.root.after(0, self.log, f"Monitor warning: {e}")
            time.sleep(POLL_SECONDS)

    def process_existing(self):
        count = 0
        for p in DOWNLOADS.iterdir():
            if p.is_file() and p.suffix.lower() == ".zip" and (p.name.lower().startswith("saves_") or p.name.lower().startswith("dec_")):
                try:
                    result = self.ws.process_zip(p)
                    if result:
                        self.handle_result(result)
                        count += 1
                except Exception as e:
                    self.log(f"ERROR processing {p.name}: {e}")
        self.log(f"Existing ZIP scan complete: {count} file(s) newly processed.")

    def handle_result(self, result):
        kind, name, session, dat, zip_copy, original = result
        if kind == "encrypted":
            self.log(f"Encrypted package copied to SaveStation: {name}")
        elif kind == "decrypted":
            self.add_session(name, session, dat, zip_copy, original)
            self.log(f"Decrypted package extracted: {name} — found {dat.name}")
        else:
            self.log(f"Decrypted package extracted but no SDATA file was found: {name}")

    def _metadata_path(self, session):
        return session / "workstation_metadata.json"

    def _read_or_create_metadata(self, session, source_name, zip_copy=None, original=None):
        meta_path = self._metadata_path(session)
        data = {}
        if meta_path.exists():
            try:
                data = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:
                data = {}
        if not data.get("save_id"):
            used = []
            for folder in (ROOT / "Decrypted").glob("*"):
                m = folder / "workstation_metadata.json"
                if m.exists():
                    try:
                        used.append(int(json.loads(m.read_text(encoding="utf-8")).get("number", 0)))
                    except Exception:
                        pass
            number = max(used, default=0) + 1
            data["number"] = number
            data["save_id"] = f"SAVE-{number:04d}"
        if not data.get("label"):
            match = re.search(r"(CUSA\d{5})", source_name, re.IGNORECASE)
            data["label"] = match.group(1).upper() if match else "Unlabelled save"
        data["source_name"] = source_name
        data.setdefault("imported_at", datetime.now().strftime("%Y-%m-%d %H:%M"))
        data.setdefault("group_name", "Unsorted")
        if zip_copy:
            data["managed_zip_path"] = str(zip_copy.resolve())
        original_paths = data.setdefault("original_download_paths", [])
        if data.get("original_download_path") and data["original_download_path"] not in original_paths:
            original_paths.append(data["original_download_path"])
        if original:
            resolved_original = str(original.resolve())
            if resolved_original not in original_paths:
                original_paths.append(resolved_original)
            data["original_download_path"] = resolved_original
        try:
            data["last_edited_at"] = datetime.fromtimestamp(find_dat(session).stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        except Exception:
            data.setdefault("last_edited_at", data["imported_at"])
        meta_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return data

    def add_session(self, name, session, dat, zip_copy=None, original=None):
        meta = self._read_or_create_metadata(session, name, zip_copy, original)
        item = {"name": name, "session": session, "dat": dat,
                "save_id": meta["save_id"], "label": meta["label"],
                "imported_at": meta.get("imported_at", "Unknown"),
                "group_name": meta.get("group_name", "Unsorted"),
                "zip_copy": Path(meta["managed_zip_path"]) if meta.get("managed_zip_path") else None,
                "original": Path(meta["original_download_path"]) if meta.get("original_download_path") else None,
                "originals": meta.get("original_download_paths", [meta["original_download_path"]] if meta.get("original_download_path") else []),
                "associated_encrypted_files": meta.get("associated_encrypted_files", []),
                "associated_backups": meta.get("associated_backups", [])}
        self.session_rows.append(item)
        iid = str(len(self.session_rows)-1)
        self.tree.insert("", "end", iid=iid,
                         values=(item["save_id"], item["label"], "READY", session.name))
        self.tree.selection_set(iid)
        self.on_select()

    def _load_existing_sessions(self):
        for session in sorted((ROOT / "Decrypted").glob("*")):
            if session.is_dir():
                dat = find_dat(session)
                if dat:
                    self.add_session(session.name, session, dat)

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            item = self.session_rows[int(sel[0])]
            return item if item is not None else None
        except (ValueError, IndexError):
            return None

    def on_select(self, event=None):
        item = self.selected()
        if not item:
            return
        self.detail_name.configure(text=f"{item['label']}  ·  {item['save_id']}")
        try:
            edited = datetime.fromtimestamp(item["dat"].stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        except OSError:
            edited = "Unavailable"
        encrypted_count = len(item.get("associated_encrypted_files", []))
        backup_count = len(item.get("associated_backups", []))
        self.detail_path.configure(text=f"Group: {item['group_name']}\nAdded: {item['imported_at']}\nLast edited: {edited}\nLinked encrypted ZIPs: {encrypted_count}\nBackups: {backup_count}\n\nSave file: {item['dat']}\n\nFolder: {item['session']}")

    def rename_selected(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a save first.")
            return
        from tkinter import simpledialog
        label = simpledialog.askstring("Rename save", "Enter a label that will help identify this save:",
                                       initialvalue=item["label"], parent=self.root)
        if label is None:
            return
        label = label.strip()
        if not label:
            messagebox.showwarning(APP_NAME, "The save label cannot be empty.")
            return
        item["label"] = label[:60]
        folder_name = re.sub(r"[^A-Za-z0-9 _-]+", "", item["label"]).strip().replace(" ", "_")[:48]
        if folder_name and folder_name != item["session"].name:
            destination = unique_path(item["session"].with_name(folder_name))
            try:
                item["session"].rename(destination)
                item["session"] = destination
                item["dat"] = find_dat(destination)
            except OSError as e:
                messagebox.showerror(APP_NAME, "The save name changed, but its folder could not be renamed: " + str(e))
        meta_path = self._metadata_path(item["session"])
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        except Exception:
            data = {}
        data.update({"save_id": item["save_id"], "label": item["label"], "source_name": item["name"], "folder_name": item["session"].name})
        meta_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        iid = self.tree.selection()[0]
        self.tree.item(iid, values=(item["save_id"], item["label"], "READY", item["session"].name))
        self.on_select()
        self.log(f"{item['save_id']} label changed to: {item['label']}")

    def change_group(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a save first.")
            return
        group = simpledialog.askstring("Change group", "Enter a group name (for example, Seth):",
                                       initialvalue=item.get("group_name", "Unsorted"), parent=self.root)
        if group is None:
            return
        group = group.strip()[:48]
        if not group:
            messagebox.showwarning(APP_NAME, "A group name cannot be empty.")
            return

        if group == item.get("group_name", "Unsorted"):
            return
        safe_group = re.sub(r"[^A-Za-z0-9_-]+", "_", group)[:48] or "Unsorted"
        associations = {
            "associated_encrypted_files": ("Encrypted", item.get("associated_encrypted_files", [])),
            "associated_backups": ("Backups", item.get("associated_backups", [])),
        }
        copied_by_key = {}
        created_paths = []
        try:
            for key, (folder_name, linked_paths) in associations.items():
                copied_by_key[key] = []
                for raw in linked_paths:
                    source_path = Path(raw).resolve()
                    if ROOT.resolve() not in source_path.parents or not source_path.exists():
                        raise ValueError(f"An associated item is missing or outside SaveStation storage: {source_path}")
                    destination_dir = ROOT / "Groups" / safe_group / item["save_id"] / folder_name
                    destination_dir.mkdir(parents=True, exist_ok=True)
                    destination = unique_path(destination_dir / source_path.name)
                    if source_path.is_dir():
                        shutil.copytree(source_path, destination)
                    else:
                        shutil.copy2(source_path, destination)
                    copied_by_key[key].append(str(destination.resolve()))
                    created_paths.append(destination)
        except Exception as e:
            for created in reversed(created_paths):
                if created.is_dir():
                    shutil.rmtree(created, ignore_errors=True)
                else:
                    created.unlink(missing_ok=True)
            messagebox.showerror(APP_NAME, f"The group was not changed because an associated item could not be copied safely: {e}")
            return

        meta_path = self._metadata_path(item["session"])
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        except Exception:
            data = {}
        data["group_name"] = group
        for key, new_paths in copied_by_key.items():
            data[key] = new_paths
        try:
            meta_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as e:
            for created in reversed(created_paths):
                if created.is_dir():
                    shutil.rmtree(created, ignore_errors=True)
                else:
                    created.unlink(missing_ok=True)
            messagebox.showerror(APP_NAME, f"The group was not changed because its save details could not be updated: {e}")
            return

        for key, (_, old_paths) in associations.items():
            for raw in old_paths:
                old_path = Path(raw).resolve()
                if ROOT.resolve() in old_path.parents and old_path.exists():
                    if old_path.is_dir():
                        shutil.rmtree(old_path)
                    else:
                        old_path.unlink()
        item["associated_encrypted_files"] = copied_by_key["associated_encrypted_files"]
        item["associated_backups"] = copied_by_key["associated_backups"]
        item["group_name"] = group
        self.on_select()
        self.log(f"{item['save_id']} and its linked files moved to group: {group}")

    def attach_encrypted(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a save first.")
            return
        chosen = filedialog.askopenfilename(
            title="Choose the encrypted saves ZIP to associate with this save",
            initialdir=str(DOWNLOADS),
            filetypes=[("Encrypted save ZIPs", "saves_*.zip"), ("ZIP files", "*.zip")]
        )
        if not chosen:
            return
        source = Path(chosen).resolve()
        if not source.is_file() or not source.name.lower().startswith("saves_") or source.suffix.lower() != ".zip":
            messagebox.showwarning(APP_NAME, "Choose an encrypted saves_*.zip file.")
            return
        safe_group = re.sub(r"[^A-Za-z0-9_-]+", "_", item.get("group_name", "Unsorted"))[:48] or "Unsorted"
        group_dir = ROOT / "Groups" / safe_group / item["save_id"] / "Encrypted"
        group_dir.mkdir(parents=True, exist_ok=True)
        copied = unique_path(group_dir / source.name)
        try:
            shutil.copy2(source, copied)
            meta_path = self._metadata_path(item["session"])
            try:
                data = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
            except Exception:
                data = {}
            linked = data.setdefault("associated_encrypted_files", [])
            linked.append(str(copied.resolve()))
            original_paths = data.setdefault("original_download_paths", [])
            resolved_source = str(source)
            if resolved_source not in original_paths:
                original_paths.append(resolved_source)
            data["group_name"] = item.get("group_name", "Unsorted")
            meta_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            item["associated_encrypted_files"] = linked
            item["originals"] = original_paths
            self.log(f"Encrypted ZIP associated with {item['save_id']}: {source.name}")
            messagebox.showinfo(APP_NAME, "A copy of the encrypted ZIP is now linked to this save. The original download was left untouched.")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Could not attach that ZIP: {e}")

    def attach_backup(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a save first.")
            return

        choice = messagebox.askyesnocancel(
            "Attach backup",
            "Choose Yes to attach a backup file, or No to attach an entire backup folder.",
            parent=self.root
        )
        if choice is None:
            return
        if choice:
            chosen = filedialog.askopenfilename(
                title="Choose a backup file",
                initialdir=str(Path.home()),
                filetypes=[("Common backup files", "*.zip *.7z *.rar *.dat *.bin *.sav"), ("All files", "*.*")]
            )
        else:
            chosen = filedialog.askdirectory(title="Choose a backup folder", initialdir=str(Path.home()))
        if not chosen:
            return

        source_path = Path(chosen).resolve()
        if not source_path.exists() or source_path == ROOT.resolve() or ROOT.resolve() in source_path.parents:
            messagebox.showwarning(APP_NAME, "Choose an existing backup outside the SaveStation folder.")
            return

        safe_group = re.sub(r"[^A-Za-z0-9_-]+", "_", item.get("group_name", "Unsorted"))[:48] or "Unsorted"
        backup_dir = ROOT / "Groups" / safe_group / item["save_id"] / "Backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        destination = unique_path(backup_dir / source_path.name)
        try:
            if source_path.is_dir():
                shutil.copytree(source_path, destination)
            else:
                shutil.copy2(source_path, destination)
            meta_path = self._metadata_path(item["session"])
            data = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
            linked = data.setdefault("associated_backups", [])
            linked.append(str(destination.resolve()))
            meta_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            item["associated_backups"] = linked
            self.on_select()
            self.log(f"Backup associated with {item['save_id']}: {source_path.name}")
            messagebox.showinfo(APP_NAME, "A copy of the backup is now linked to this save. The original was left untouched.")
        except Exception as e:
            if destination.is_dir():
                shutil.rmtree(destination, ignore_errors=True)
            else:
                destination.unlink(missing_ok=True)
            messagebox.showerror(APP_NAME, f"Could not attach that backup: {e}")

    def delete_selected(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a save first.")
            return

        originals = [Path(path).resolve() for path in item.get("originals", [])]
        if not originals and item.get("original"):
            originals = [Path(item["original"]).resolve()]
        delete_original = tk.BooleanVar(value=False)
        dialog = tk.Toplevel(self.root)
        dialog.title("Remove save")
        dialog.configure(bg=C["panel"])
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text=f"Remove {item['save_id']} — {item['label']}?",
                 bg=C["panel"], fg=C["ivory"], font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=18, pady=(18, 10))
        lines = [
            "The following SaveStation files will be removed:",
            f"• Extracted save folder: {item['session']}",
            f"• Decrypted ZIP copy: {item.get('zip_copy') or 'No tracked copy'}",
            *[f"• Associated encrypted ZIP: {path}" for path in item.get("associated_encrypted_files", [])],
            *[f"• Associated backup: {path}" for path in item.get("associated_backups", [])],
            "",
            "Your original download and USB files are kept unless you choose otherwise."
        ]
        tk.Label(dialog, text="\n".join(lines), bg=C["panel"], fg=C["muted"],
                 justify="left", wraplength=620).pack(anchor="w", padx=18)
        original_option = tk.Frame(dialog, bg=C["panel"])
        original_option.pack(fill="x", padx=18, pady=(14, 12))
        original_toggle = tk.Checkbutton(
            original_option,
            text="Also delete the original ZIP downloads from Downloads",
            variable=delete_original, bg=C["panel"], fg=C["ivory"],
            selectcolor=C["panel2"], activebackground=C["panel"],
            activeforeground=C["ivory"], disabledforeground=C["muted2"],
            font=("Segoe UI Semibold", 9), anchor="w",
            state=("normal" if originals else "disabled")
        )
        original_toggle.pack(anchor="w")
        if originals:
            tk.Label(original_option, text="Off by default. These originals are kept unless you turn this on:",
                     bg=C["panel"], fg=C["muted"], font=("Segoe UI", 8)).pack(anchor="w", padx=(24, 0), pady=(3, 2))
            tk.Label(original_option, text="\n".join(str(path) for path in originals),
                     bg=C["panel"], fg=C["muted2"], font=("Consolas", 8),
                     justify="left", wraplength=620).pack(anchor="w", padx=(24, 0))
        else:
            tk.Label(original_option, text="No original ZIP downloads are linked to this save.",
                     bg=C["panel"], fg=C["muted"], font=("Segoe UI", 8)).pack(anchor="w", padx=(24, 0), pady=(3, 0))
        approved = {"value": False}

        def review_removal():
            targets = [
                ("Extracted save folder", item["session"]),
                ("SaveStation ZIP copy", item.get("zip_copy"))
            ]
            targets.extend(("Associated encrypted ZIP", path) for path in item.get("associated_encrypted_files", []))
            targets.extend(("Associated backup", path) for path in item.get("associated_backups", []))
            if delete_original.get():
                targets.extend(("Original Downloads ZIP", path) for path in originals)
            preview = "\n".join(f"• {label}: {path}" for label, path in targets if path)
            if messagebox.askyesno("Confirm removal", "This cannot be undone. Remove exactly these files?\n\n" + preview,
                                   icon="warning", parent=dialog):
                approved["value"] = True
                dialog.destroy()

        buttons = tk.Frame(dialog, bg=C["panel"])
        buttons.pack(fill="x", padx=18, pady=(0, 18))
        tk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right", padx=(8, 0))
        tk.Button(buttons, text="Review removal", command=review_removal,
                  bg=C["red"], fg="white", relief="flat", padx=12, pady=7).pack(side="right")
        self.root.wait_window(dialog)
        if not approved["value"]:
            return

        managed_root = ROOT.resolve()
        targets = [item["session"], item.get("zip_copy")]
        targets.extend(item.get("associated_encrypted_files", []))
        targets.extend(item.get("associated_backups", []))
        if delete_original.get():
            targets.extend(originals)
        try:
            # Validate every target before deleting anything to avoid partial removal.
            validated = []
            original_set = set(originals)
            for raw_path in targets:
                if not raw_path:
                    continue
                path = Path(raw_path).resolve()
                is_original_download = path in original_set
                if is_original_download:
                    if (path.parent != DOWNLOADS.resolve() or path.suffix.lower() != ".zip"
                            or not (path.name.lower().startswith("dec_") or path.name.lower().startswith("saves_"))):
                        raise ValueError(f"Original ZIP is no longer directly inside Downloads; it was kept: {path}")
                elif path == managed_root or managed_root not in path.parents:
                    raise ValueError(f"Refusing to remove a path outside SaveStation storage: {path}")
                validated.append((path, is_original_download))

            for path, is_original_download in validated:
                if not path.exists():
                    continue
                if path.is_dir() and not is_original_download:
                    shutil.rmtree(path)
                elif path.is_file():
                    path.unlink()
            iid = self.tree.selection()[0]
            self.tree.delete(iid)
            self.session_rows[int(iid)] = None
            self.detail_name.configure(text="No save selected")
            self.detail_path.configure(text="Select a save to see its details.")
            self.log(f"Removed {item['save_id']} and its tracked SaveStation files.")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Some files were kept because a safety check failed:\n{e}")

    def import_folder(self):
        chosen = filedialog.askdirectory(title="Choose a folder containing an existing PS4 save")
        if not chosen:
            return
        folder = Path(chosen)
        if not find_dat(folder):
            messagebox.showwarning(APP_NAME, "I could not find SDATA000.DAT or SDATA.DAT in that folder.")
            return
        destination = unique_path(ROOT / "Decrypted" / f"Imported_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{folder.name}")
        try:
            shutil.copytree(folder, destination)
            self.add_session(folder.name, destination, find_dat(destination))
            self.log(f"Added a copy of the selected folder: {folder}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Could not add that folder:\n{e}")

    def locate_selected(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a decrypted session first.")
            return
        path = item["dat"]
        if not path.exists():
            messagebox.showerror(APP_NAME, "The DAT file is no longer at its recorded location.")
            return
        subprocess.Popen(["explorer.exe", f"/select,{path}"])

    def copy_selected(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a decrypted session first.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(str(item["dat"]))
        self.root.update()
        self.log("Selected DAT path copied to clipboard.")

    def open_session(self):
        item = self.selected()
        if not item:
            messagebox.showinfo(APP_NAME, "Select a decrypted session first.")
            return
        os.startfile(str(item["session"]))

    def open_root(self):
        os.startfile(str(ROOT))

    def close(self):
        self.ws.running = False
        self.root.destroy()

if __name__ == "__main__":
    if os.name != "nt":
        print("SaveStation is designed for Windows.")
        sys.exit(1)
    enable_windows_dpi_awareness()
    prepare_storage()
    App(tk.Tk()).root.mainloop()
