"""
Enhanced command executor - regex-driven dynamic command patterns (Windows-first).

Goal: fast, demo-friendly command execution WITHOUT requiring an AI model.
Approach: try patterns in order, extract variables, then execute via subprocess/webbrowser/pyautogui.

Notes:
- Designed to be safe-by-default in the standalone test harness (dry-run).
- In the agent integration, this runs "live" (dry_run=False).
"""

from __future__ import annotations

import os
import re
import subprocess
import time
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Optional

import pyautogui


@dataclass(frozen=True)
class ExecResult:
    success: bool
    result: str
    action: str
    details: Optional[Dict[str, str]] = None

    def to_dict(self) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "success": self.success,
            "result": self.result,
            "action": self.action,
        }
        if self.details:
            payload["details"] = self.details
        return payload


def _home_special_folder(name: str) -> Path:
    home = Path.home()
    key = name.strip().lower()
    mapping = {
        "desktop": home / "Desktop",
        "downloads": home / "Downloads",
        "documents": home / "Documents",
        "docs": home / "Documents",
        "pictures": home / "Pictures",
        "pics": home / "Pictures",
        "music": home / "Music",
        "videos": home / "Videos",
    }
    return mapping.get(key, home)


def _looks_like_url(text: str) -> bool:
    t = text.strip()
    return bool(re.match(r"^(https?://|www\.)\S+$", t, flags=re.IGNORECASE)) or (
        "." in t and " " not in t and "\\" not in t and "/" not in t and len(t) >= 4
    )


def _normalize_url(text: str) -> str:
    t = text.strip()
    if re.match(r"^https?://", t, flags=re.IGNORECASE):
        return t
    if t.lower().startswith("www."):
        return "https://" + t
    if _looks_like_url(t):
        return "https://" + t
    return t


class EnhancedExecutor:
    """
    Regex-based command executor.

    Return shape (dict) is compatible with the demo prompt:
      {success: bool, result: str, action: str, ...}
    """

    def __init__(self, *, dry_run: bool = False) -> None:
        self.dry_run = dry_run
        self.is_windows = os.name == "nt"

        # A small set of common app aliases -> executables / launch targets.
        self._app_map = {
            "chrome": "chrome.exe",
            "google chrome": "chrome.exe",
            "edge": "msedge.exe",
            "microsoft edge": "msedge.exe",
            "firefox": "firefox.exe",
            "notepad": "notepad.exe",
            "calculator": "calc.exe",
            "calc": "calc.exe",
            "paint": "mspaint.exe",
            "word": "winword.exe",
            "excel": "excel.exe",
            "powerpoint": "powerpnt.exe",
            "vscode": "code.exe",
            "vs code": "code.exe",
            "visual studio code": "code.exe",
            "cmd": "cmd.exe",
            "command prompt": "cmd.exe",
            "powershell": "powershell.exe",
            "terminal": "wt.exe",
            "task manager": "taskmgr.exe",
            "explorer": "explorer.exe",
            "file explorer": "explorer.exe",
            "settings": "ms-settings:",
            "camera": "microsoft.windows.camera:",
        }

        self._site_map = {
            "youtube": "https://youtube.com",
            "gmail": "https://mail.google.com",
            "google": "https://google.com",
            "instagram": "https://instagram.com",
            "twitter": "https://twitter.com",
            "x": "https://twitter.com",
            "facebook": "https://facebook.com",
            "reddit": "https://reddit.com",
            "github": "https://github.com",
            "stackoverflow": "https://stackoverflow.com",
            "linkedin": "https://linkedin.com",
            "netflix": "https://netflix.com",
            "spotify": "https://open.spotify.com",
            "figma": "https://figma.com",
            "behance": "https://behance.net",
            "dribbble": "https://dribbble.com",
            "pinterest": "https://pinterest.com",
            "wikipedia": "https://wikipedia.org",
        }

        # Ordered handlers: first match wins.
        self._handlers: list[Callable[[str, str], Optional[ExecResult]]] = [
            # App + system launching
            self._open_app,
            self._close_app,
            self._open_file_explorer,
            self._open_folder,
            self._open_settings,
            self._open_task_manager,
            # Web & search
            self._youtube_search,
            self._web_search,
            self._open_known_website,
            self._open_any_website,
            self._gmail_compose,
            self._maps_search,
            self._wiki_search,
            self._image_search,
            # Files & folders
            self._create_folder,
            self._create_text_file,
            self._list_files,
            self._move_by_extension,
            self._copy_file,
            self._move_file,
            self._rename_file,
            self._delete_file,
            self._organize_downloads_by_type,
            # Window / keyboard / UI actions
            self._window_control,
            self._type_text,
            self._clipboard_history,
            self._system_commands,
            self._volume_control,
            self._media_control,
        ]

    def execute_command(self, user_input: str) -> Dict[str, object]:
        cmd_raw = (user_input or "").strip()
        cmd_l = cmd_raw.lower().strip()

        if not cmd_l:
            return ExecResult(False, "Empty command.", "unknown").to_dict()

        for handler in self._handlers:
            try:
                res = handler(cmd_raw, cmd_l)
            except Exception as e:
                # Handler errors shouldn't crash the agent; treat as a recognized failure
                return ExecResult(False, f"Command failed: {e}", handler.__name__).to_dict()
            if res is not None:
                return res.to_dict()

        return ExecResult(
            False,
            "I didn't recognize that. Try: 'open chrome', 'search youtube for lo-fi art', "
            "'create folder Project Files on desktop', 'screenshot', 'show desktop'.",
            "unknown",
        ).to_dict()

    # ----------------------------
    # Utilities (execution)
    # ----------------------------

    def _run_start(self, target: str) -> None:
        if self.dry_run:
            return
        # Use cmd's "start" for consistent behavior
        subprocess.Popen(f'cmd /c start "" "{target}"', shell=True)

    def _run_cmd(self, command: str) -> subprocess.CompletedProcess:
        if self.dry_run:
            return subprocess.CompletedProcess(args=command, returncode=0, stdout=b"", stderr=b"")
        return subprocess.run(command, shell=True, capture_output=True)

    # ----------------------------
    # CATEGORY: App launching (dynamic)
    # ----------------------------

    def _open_app(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\b(?:open|launch|start|run)\s+(?:the\s+)?(.+?)\s*$", cmd_l)
        if not m:
            return None

        app_phrase = m.group(1).strip()
        app_phrase = re.sub(r"\b(app|application|program)\b", "", app_phrase).strip()
        if not app_phrase:
            return None

        target = self._app_map.get(app_phrase)
        if not target:
            # Try a few heuristics: if user already gave ".exe", keep it; otherwise attempt "<name>.exe"
            if app_phrase.endswith(".exe"):
                target = app_phrase
            else:
                target = app_phrase

        try:
            self._run_start(target)
            return ExecResult(True, f"Opened {app_phrase}.", "open_app", {"target": target})
        except Exception as e:
            return ExecResult(False, f"Failed to open {app_phrase}: {e}", "open_app", {"target": target})

    def _close_app(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\b(?:close|quit|exit|kill|end)\s+(?:the\s+)?(.+?)\s*$", cmd_l)
        if not m:
            return None

        app = m.group(1).strip()
        app = re.sub(r"\b(app|application|program)\b", "", app).strip()
        if not app:
            return None

        # taskkill needs the process image name; best effort mapping.
        image = self._app_map.get(app, app)
        if not image.lower().endswith(".exe") and ":" not in image:
            image = f"{image}.exe"

        try:
            cp = self._run_cmd(f'taskkill /IM "{image}" /F')
            ok = cp.returncode == 0
            return ExecResult(ok, f"{'Closed' if ok else 'Failed to close'} {app}.", "close_app", {"image": image})
        except Exception as e:
            return ExecResult(False, f"Failed to close {app}: {e}", "close_app", {"image": image})

    def _open_task_manager(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if "task manager" not in cmd_l:
            return None
        self._run_start("taskmgr.exe")
        return ExecResult(True, "Opened Task Manager.", "open_task_manager")

    def _open_file_explorer(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if not re.search(r"\b(?:open|launch|start)\s+(?:file\s+explorer|explorer)\b", cmd_l):
            return None
        self._run_start("explorer.exe")
        return ExecResult(True, "Opened File Explorer.", "open_file_explorer")

    def _open_folder(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\b(?:open|show)\s+(?:the\s+)?(?:folder|directory)\s+(.+?)\s*$", cmd_l)
        if not m:
            # Convenience: "open downloads" / "open desktop"
            m2 = re.search(r"\b(?:open|show)\s+(desktop|downloads|documents|pictures|music|videos)\b", cmd_l)
            if not m2:
                return None
            folder = _home_special_folder(m2.group(1))
            self._run_start(str(folder))
            return ExecResult(True, f"Opened {m2.group(1)}.", "open_folder", {"path": str(folder)})

        folder_text = m.group(1).strip().strip('"').strip("'")
        if not folder_text:
            return None

        # Resolve common names, else treat as a path relative to home.
        if folder_text.lower() in {"desktop", "downloads", "documents", "docs", "pictures", "pics", "music", "videos"}:
            folder = _home_special_folder(folder_text)
        else:
            p = Path(folder_text)
            folder = p if p.is_absolute() else (Path.home() / folder_text)

        self._run_start(str(folder))
        return ExecResult(True, f"Opened folder: {folder}.", "open_folder", {"path": str(folder)})

    def _open_settings(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if not re.search(r"\b(?:open|launch|start)\s+settings\b", cmd_l):
            return None

        # Optional deep-links
        deep_links = {
            "wifi": "ms-settings:network-wifi",
            "bluetooth": "ms-settings:bluetooth",
            "display": "ms-settings:display",
            "sound": "ms-settings:sound",
            "privacy": "ms-settings:privacy",
            "updates": "ms-settings:windowsupdate",
            "windows update": "ms-settings:windowsupdate",
        }
        for k, v in deep_links.items():
            if k in cmd_l:
                self._run_start(v)
                return ExecResult(True, f"Opened Settings ({k}).", "open_settings", {"target": v})

        self._run_start("ms-settings:")
        return ExecResult(True, "Opened Settings.", "open_settings", {"target": "ms-settings:"})

    # ----------------------------
    # CATEGORY: Web & search (dynamic)
    # ----------------------------

    def _web_search(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if "youtube" in cmd_l:
            return None
        m = re.search(r"\b(?:search|google|find)\s+(?:google\s+for\s+|for\s+)?(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        query = m.group(1).strip()
        if not query:
            return None
        query = re.sub(r"\s+(on|in)\s+google\s*$", "", query, flags=re.IGNORECASE).strip()
        url = f'https://www.google.com/search?q={query.replace(" ", "+")}'
        if not self.dry_run:
            webbrowser.open(url)
        return ExecResult(True, f"Searching Google for '{query}'.", "web_search", {"query": query})

    def _youtube_search(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        # Examples:
        # - "search youtube for lo-fi beats"
        # - "youtube search lo-fi beats"
        # - "search on youtube for lo-fi beats"
        m = re.search(
            r"\b(?:search\s+(?:on\s+)?youtube\s+for|search\s+youtube\s+for|youtube\s+search|youtube\s+for)\s+(.+?)\s*$",
            cmd_raw,
            flags=re.IGNORECASE,
        )
        if not m:
            return None
        query = m.group(1).strip()
        if not query:
            return None
        url = f'https://www.youtube.com/results?search_query={query.replace(" ", "+")}'
        if not self.dry_run:
            webbrowser.open(url)
        return ExecResult(True, f"Searching YouTube for '{query}'.", "youtube_search", {"query": query})

    def _open_known_website(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if not re.search(r"\b(?:open|go\s+to|visit)\b", cmd_l):
            return None
        for name, url in self._site_map.items():
            if re.search(rf"\b{re.escape(name)}\b", cmd_l):
                if not self.dry_run:
                    webbrowser.open(url)
                return ExecResult(True, f"Opening {name}.", "open_website", {"url": url})
        return None

    def _open_any_website(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\b(?:open|go\s+to|visit)\s+(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        target = m.group(1).strip().strip('"').strip("'")
        if not target:
            return None
        if not _looks_like_url(target):
            return None
        url = _normalize_url(target)
        if not self.dry_run:
            webbrowser.open(url)
        return ExecResult(True, f"Opening {url}.", "open_any_website", {"url": url})

    def _gmail_compose(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if "gmail" not in cmd_l:
            return None
        if not re.search(r"\b(compose|write|new\s+email|draft)\b", cmd_l):
            return None
        url = "https://mail.google.com/mail/?view=cm&fs=1"
        if not self.dry_run:
            webbrowser.open(url)
        return ExecResult(True, "Opening Gmail compose.", "gmail_compose", {"url": url})

    def _maps_search(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\b(?:maps|google\s+maps)\s+(?:for\s+)?(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        q = m.group(1).strip()
        if not q:
            return None
        url = f"https://www.google.com/maps/search/{q.replace(' ', '+')}"
        if not self.dry_run:
            webbrowser.open(url)
        return ExecResult(True, f"Searching Maps for '{q}'.", "maps_search", {"query": q})

    def _wiki_search(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\b(?:wikipedia|wiki)\s+(?:for\s+)?(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        topic = m.group(1).strip()
        if not topic:
            return None
        url = f"https://en.wikipedia.org/wiki/Special:Search?search={topic.replace(' ', '+')}"
        if not self.dry_run:
            webbrowser.open(url)
        return ExecResult(True, f"Searching Wikipedia for '{topic}'.", "wiki_search", {"topic": topic})

    def _image_search(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\b(?:image\s+search|images)\s+(?:for\s+)?(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        q = m.group(1).strip()
        if not q:
            return None
        url = f"https://www.google.com/search?tbm=isch&q={q.replace(' ', '+')}"
        if not self.dry_run:
            webbrowser.open(url)
        return ExecResult(True, f"Searching images for '{q}'.", "image_search", {"query": q})

    # ----------------------------
    # CATEGORY: File operations (dynamic)
    # ----------------------------

    def _create_folder(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(
            r"\b(?:create|make|new)\s+(?:folder|directory)\s+(?:called|named)?\s*(.+?)(?:\s+on\s+(desktop|downloads|documents|pictures))?\s*$",
            cmd_raw,
            flags=re.IGNORECASE,
        )
        if not m:
            return None
        folder_name = (m.group(1) or "").strip().strip('"').strip("'")
        location = (m.group(2) or "desktop").strip().lower()
        if not folder_name:
            return None

        base = _home_special_folder(location)
        folder_path = base / folder_name
        try:
            if not self.dry_run:
                folder_path.mkdir(parents=True, exist_ok=True)
            return ExecResult(True, f"Created folder '{folder_name}' in {location}.", "create_folder", {"path": str(folder_path)})
        except Exception as e:
            return ExecResult(False, f"Failed to create folder: {e}", "create_folder", {"path": str(folder_path)})

    def _create_text_file(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(
            r"\b(?:create|make|new)\s+(?:file|text\s+file)\s+(?:called|named)?\s*(.+?)(?:\s+with\s+text\s+(.+?))?(?:\s+on\s+(desktop|downloads|documents|pictures))?\s*$",
            cmd_raw,
            flags=re.IGNORECASE,
        )
        if not m:
            return None
        name = (m.group(1) or "").strip().strip('"').strip("'")
        text = (m.group(2) or "").strip().strip('"').strip("'")
        location = (m.group(3) or "desktop").strip().lower()
        if not name:
            return None
        if "." not in name:
            name = name + ".txt"
        base = _home_special_folder(location)
        path = base / name
        try:
            if not self.dry_run:
                path.write_text(text or "", encoding="utf-8")
            return ExecResult(True, f"Created file '{name}' in {location}.", "create_text_file", {"path": str(path)})
        except Exception as e:
            return ExecResult(False, f"Failed to create file: {e}", "create_text_file", {"path": str(path)})

    def _list_files(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(
            r"\b(?:list|show)\s+(?:files|items)\s+(?:in|inside)\s+(.+?)\s*$",
            cmd_raw,
            flags=re.IGNORECASE,
        )
        if not m:
            return None
        folder_text = (m.group(1) or "").strip().strip('"').strip("'")
        if not folder_text:
            return None
        if folder_text.lower() in {"desktop", "downloads", "documents", "docs", "pictures", "pics", "music", "videos"}:
            folder = _home_special_folder(folder_text)
        else:
            p = Path(folder_text)
            folder = p if p.is_absolute() else (Path.home() / folder_text)

        try:
            if self.dry_run:
                return ExecResult(True, f"Listed files in {folder} (dry-run).", "list_files", {"path": str(folder)})
            if not folder.exists() or not folder.is_dir():
                return ExecResult(False, f"Folder not found: {folder}", "list_files", {"path": str(folder)})
            names = [p.name for p in folder.iterdir()]
            preview = ", ".join(names[:20]) + (" ..." if len(names) > 20 else "")
            return ExecResult(True, f"{len(names)} items in {folder}: {preview}", "list_files", {"path": str(folder)})
        except Exception as e:
            return ExecResult(False, f"Failed to list files: {e}", "list_files", {"path": str(folder)})

    def _move_by_extension(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        # "move png files from downloads to pictures"
        m = re.search(
            r"\bmove\s+(\.\w+|\w+)\s+(?:files|file)\s+from\s+(desktop|downloads|documents|pictures|music|videos)\s+to\s+(desktop|downloads|documents|pictures|music|videos)\b",
            cmd_l,
        )
        if not m:
            return None
        ext = m.group(1).lower()
        if not ext.startswith("."):
            ext = "." + ext
        src = _home_special_folder(m.group(2))
        dst = _home_special_folder(m.group(3))
        try:
            moved = 0
            if not self.dry_run:
                dst.mkdir(parents=True, exist_ok=True)
                for f in src.glob(f"*{ext}"):
                    if f.is_file():
                        f.rename(dst / f.name)
                        moved += 1
            return ExecResult(True, f"Moved {moved} {ext} files from {m.group(2)} to {m.group(3)}.", "move_by_extension")
        except Exception as e:
            return ExecResult(False, f"Failed to move files: {e}", "move_by_extension")

    def _copy_file(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\bcopy\s+file\s+(.+?)\s+to\s+(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        src = Path(m.group(1).strip().strip('"').strip("'"))
        dst = Path(m.group(2).strip().strip('"').strip("'"))
        if not src.is_absolute():
            src = Path.home() / src
        if not dst.is_absolute():
            dst = Path.home() / dst
        try:
            if self.dry_run:
                return ExecResult(True, f"Copied {src.name} to {dst} (dry-run).", "copy_file", {"src": str(src), "dst": str(dst)})
            if not src.exists() or not src.is_file():
                return ExecResult(False, f"Source file not found: {src}", "copy_file", {"src": str(src), "dst": str(dst)})
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
            return ExecResult(True, f"Copied {src.name} to {dst}.", "copy_file", {"src": str(src), "dst": str(dst)})
        except Exception as e:
            return ExecResult(False, f"Failed to copy file: {e}", "copy_file", {"src": str(src), "dst": str(dst)})

    def _move_file(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\bmove\s+file\s+(.+?)\s+to\s+(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            # Back-compat with the original prompt: "move pdf files ..."
            if "move" in cmd_l and "pdf" in cmd_l and "downloads" in cmd_l and "documents" in cmd_l:
                src = _home_special_folder("downloads")
                dst = _home_special_folder("documents")
                try:
                    moved = 0
                    if not self.dry_run:
                        for f in src.glob("*.pdf"):
                            if f.is_file():
                                f.rename(dst / f.name)
                                moved += 1
                    return ExecResult(True, f"Moved {moved} PDF files to Documents.", "move_pdfs")
                except Exception as e:
                    return ExecResult(False, f"Failed to move PDFs: {e}", "move_pdfs")
            return None

        src = Path(m.group(1).strip().strip('"').strip("'"))
        dst = Path(m.group(2).strip().strip('"').strip("'"))
        if not src.is_absolute():
            src = Path.home() / src
        if not dst.is_absolute():
            dst = Path.home() / dst
        try:
            if self.dry_run:
                return ExecResult(True, f"Moved {src.name} to {dst} (dry-run).", "move_file", {"src": str(src), "dst": str(dst)})
            if not src.exists() or not src.is_file():
                return ExecResult(False, f"Source file not found: {src}", "move_file", {"src": str(src), "dst": str(dst)})
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dst)
            return ExecResult(True, f"Moved {src.name} to {dst}.", "move_file", {"src": str(src), "dst": str(dst)})
        except Exception as e:
            return ExecResult(False, f"Failed to move file: {e}", "move_file", {"src": str(src), "dst": str(dst)})

    def _rename_file(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\brename\s+file\s+(.+?)\s+to\s+(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        src = Path(m.group(1).strip().strip('"').strip("'"))
        new_name = m.group(2).strip().strip('"').strip("'")
        if not src.is_absolute():
            src = Path.home() / src
        if not new_name:
            return None
        dst = src.parent / new_name
        try:
            if self.dry_run:
                return ExecResult(True, f"Renamed {src.name} to {dst.name} (dry-run).", "rename_file", {"src": str(src), "dst": str(dst)})
            if not src.exists():
                return ExecResult(False, f"File not found: {src}", "rename_file", {"src": str(src), "dst": str(dst)})
            src.rename(dst)
            return ExecResult(True, f"Renamed to {dst.name}.", "rename_file", {"src": str(src), "dst": str(dst)})
        except Exception as e:
            return ExecResult(False, f"Failed to rename file: {e}", "rename_file", {"src": str(src), "dst": str(dst)})

    def _delete_file(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        m = re.search(r"\bdelete\s+file\s+(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        target = Path(m.group(1).strip().strip('"').strip("'"))
        if not target.is_absolute():
            target = Path.home() / target

        # Guardrail: only allow deletes within the user's home directory
        try:
            home = Path.home().resolve()
            resolved = target.resolve()
            if home not in resolved.parents and resolved != home:
                return ExecResult(False, f"Refusing to delete outside your home folder: {resolved}", "delete_file", {"path": str(resolved)})
        except Exception:
            # If path resolution fails, refuse
            return ExecResult(False, "Refusing to delete an unresolvable path.", "delete_file", {"path": str(target)})

        try:
            if self.dry_run:
                return ExecResult(True, f"Deleted {target} (dry-run).", "delete_file", {"path": str(target)})
            if not target.exists() or not target.is_file():
                return ExecResult(False, f"File not found: {target}", "delete_file", {"path": str(target)})
            target.unlink()
            return ExecResult(True, f"Deleted {target.name}.", "delete_file", {"path": str(target)})
        except Exception as e:
            return ExecResult(False, f"Failed to delete file: {e}", "delete_file", {"path": str(target)})

    def _organize_downloads_by_type(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if not re.search(r"\b(?:organize|sort|clean\s+up)\s+(?:my\s+)?downloads\b", cmd_l):
            return None
        downloads = _home_special_folder("downloads")
        docs = _home_special_folder("documents")
        pics = _home_special_folder("pictures")
        music = _home_special_folder("music")
        videos = _home_special_folder("videos")
        mapping = {
            (".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".txt"): docs / "Downloads-Docs",
            (".png", ".jpg", ".jpeg", ".gif", ".webp"): pics / "Downloads-Images",
            (".mp3", ".wav", ".flac", ".m4a"): music / "Downloads-Audio",
            (".mp4", ".mov", ".mkv", ".webm"): videos / "Downloads-Video",
            (".zip", ".7z", ".rar"): downloads / "Archives",
        }
        try:
            moved = 0
            if not self.dry_run:
                for f in downloads.iterdir():
                    if not f.is_file():
                        continue
                    ext = f.suffix.lower()
                    for exts, folder in mapping.items():
                        if ext in exts:
                            folder.mkdir(parents=True, exist_ok=True)
                            f.rename(folder / f.name)
                            moved += 1
                            break
            return ExecResult(True, f"Organized Downloads ({moved} files moved).", "organize_downloads")
        except Exception as e:
            return ExecResult(False, f"Failed to organize downloads: {e}", "organize_downloads")

    # ----------------------------
    # CATEGORY: Window / UI actions
    # ----------------------------

    def _window_control(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if "maximize" in cmd_l:
            if not self.dry_run:
                pyautogui.hotkey("win", "up")
            return ExecResult(True, "Maximized window.", "maximize_window")
        if "minimize" in cmd_l:
            if not self.dry_run:
                pyautogui.hotkey("win", "down")
            return ExecResult(True, "Minimized window.", "minimize_window")
        if "close window" in cmd_l or "close this" in cmd_l:
            if not self.dry_run:
                pyautogui.hotkey("alt", "f4")
            return ExecResult(True, "Closed window.", "close_window")
        if "switch window" in cmd_l or "alt tab" in cmd_l:
            if not self.dry_run:
                pyautogui.hotkey("alt", "tab")
            return ExecResult(True, "Switched window.", "switch_window")
        return None

    def _type_text(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        # "type hello world" or "type 'hello world'"
        m = re.search(r"\btype\s+(.+?)\s*$", cmd_raw, flags=re.IGNORECASE)
        if not m:
            return None
        text = m.group(1).strip()
        if not text:
            return None
        # Strip wrapping quotes if present
        if (text.startswith('"') and text.endswith('"')) or (text.startswith("'") and text.endswith("'")):
            text = text[1:-1]
        if not self.dry_run:
            pyautogui.write(text, interval=0.02)
        return ExecResult(True, f"Typed: {text[:80]}{'...' if len(text) > 80 else ''}", "type_text")

    def _clipboard_history(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if not re.search(r"\b(?:clipboard\s+history|show\s+clipboard)\b", cmd_l):
            return None
        if not self.dry_run:
            pyautogui.hotkey("win", "v")
        return ExecResult(True, "Opened clipboard history.", "clipboard_history")

    # ----------------------------
    # CATEGORY: System commands
    # ----------------------------

    def _system_commands(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if "screenshot" in cmd_l or "screen capture" in cmd_l:
            try:
                desktop = _home_special_folder("desktop")
                filename = f"screenshot_{int(time.time())}.png"
                path = desktop / filename
                if not self.dry_run:
                    shot = pyautogui.screenshot()
                    shot.save(path)
                return ExecResult(True, f"Saved screenshot to {path}.", "screenshot", {"path": str(path)})
            except Exception as e:
                return ExecResult(False, f"Screenshot failed: {e}", "screenshot")

        if "show desktop" in cmd_l or "minimize all" in cmd_l:
            if not self.dry_run:
                pyautogui.hotkey("win", "d")
            return ExecResult(True, "Showing desktop.", "show_desktop")

        if "lock" in cmd_l and "screen" in cmd_l:
            try:
                self._run_cmd("rundll32.exe user32.dll,LockWorkStation")
                return ExecResult(True, "Locked screen.", "lock_screen")
            except Exception as e:
                return ExecResult(False, f"Failed to lock screen: {e}", "lock_screen")

        return None

    def _volume_control(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if "mute" in cmd_l and "volume" in cmd_l or cmd_l.strip() == "mute":
            if not self.dry_run:
                pyautogui.press("volumemute")
            return ExecResult(True, "Toggled mute.", "volume_mute")

        m = re.search(r"\b(?:set\s+)?volume\s+(?:to\s+)?(\d{1,3})\b", cmd_l)
        if not m:
            return None
        value = max(0, min(100, int(m.group(1))))
        # Without extra dependencies, approximate via key presses:
        # 1) mute off (toggle twice to ensure audible state is not stuck muted)
        # 2) set to 0 by pressing volumedown many times
        # 3) press volumeup N times
        if not self.dry_run:
            pyautogui.press("volumemute")
            pyautogui.press("volumemute")
            for _ in range(50):
                pyautogui.press("volumedown")
            steps = round(value / 2)  # heuristic
            for _ in range(steps):
                pyautogui.press("volumeup")
        return ExecResult(True, f"Set volume to ~{value}%.", "set_volume", {"value": str(value)})

    def _media_control(self, cmd_raw: str, cmd_l: str) -> Optional[ExecResult]:
        if re.search(r"\b(play|pause|play\s*/\s*pause)\b", cmd_l):
            if not self.dry_run:
                pyautogui.press("playpause")
            return ExecResult(True, "Toggled play/pause.", "media_play_pause")
        if "next" in cmd_l and re.search(r"\b(song|track)\b", cmd_l):
            if not self.dry_run:
                pyautogui.press("nexttrack")
            return ExecResult(True, "Next track.", "media_next")
        if "previous" in cmd_l and re.search(r"\b(song|track)\b", cmd_l):
            if not self.dry_run:
                pyautogui.press("prevtrack")
            return ExecResult(True, "Previous track.", "media_prev")
        return None


if __name__ == "__main__":
    # Safe-by-default local smoke test:
    # - Set HYPEROS_LIVE_TEST=1 to actually perform actions (opens apps/websites, types, etc.)
    dry = os.getenv("HYPEROS_LIVE_TEST") != "1"
    executor = EnhancedExecutor(dry_run=dry)

    test_commands = [
        "open chrome",
        "search youtube for digital art",
        "search google for AI agents",
        "open instagram",
        "open https://example.com",
        "create folder My Project Files on desktop",
        "create file expo_notes with text Hello Science Expo on desktop",
        "list files in downloads",
        "move pdf files from downloads to documents",
        "move png files from downloads to pictures",
        "organize downloads",
        "open settings wifi",
        "open task manager",
        "take a screenshot",
        "show desktop",
        "maximize window",
        "minimize window",
        "close window",
        "clipboard history",
        "set volume to 30",
        "mute volume",
        "play pause",
        "next track",
        "previous track",
        "type 'Hello from HyperOS!'",
        "lock screen",
        "maps for coffee near me",
        "wikipedia for bauhaus",
        "image search for surreal collage",
        "open folder downloads",
    ]

    print(f"EnhancedExecutor test (dry_run={dry}):\n")
    for cmd in test_commands:
        res = executor.execute_command(cmd)
        print(f"- {cmd}\n  -> {res}\n")

