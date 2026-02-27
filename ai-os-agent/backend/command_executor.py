"""Command execution engine - performs real automation"""

import os
import shutil
import subprocess
import time
from pathlib import Path

_PYAUTOGUI = None


def _get_pyautogui():
    global _PYAUTOGUI
    if _PYAUTOGUI is not None:
        return _PYAUTOGUI
    import pyautogui

    pyautogui.PAUSE = 0.3
    pyautogui.FAILSAFE = True
    _PYAUTOGUI = pyautogui
    return _PYAUTOGUI


class CommandExecutor:
    def __init__(self):
        self.last_action = None

    def execute(self, action):
        action_type = action.get("type")

        try:
            if action_type == "file_operation":
                return self._execute_file_operation(action)
            if action_type == "app_control":
                return self._execute_app_control(action)
            if action_type == "system_control":
                return self._execute_system_control(action)
            if action_type == "window_control":
                return self._execute_window_control(action)
            if action_type == "input_automation":
                return self._execute_input_automation(action)
            if action_type == "wait":
                seconds = float(action.get("seconds", 1))
                time.sleep(seconds)
                return {"success": True, "result": f"Waited {seconds} seconds"}

            return {"success": False, "error": f"Unknown action type: {action_type}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _expand_path(self, p: str) -> Path:
        if not p:
            return Path("")
        p = os.path.expandvars(p)
        return Path(p).expanduser()

    def _execute_file_operation(self, action):
        operation = (action.get("action") or "").lower()
        source = self._expand_path(action.get("source", ""))
        destination = self._expand_path(action.get("destination", ""))
        filters = action.get("filters", {}) or {}

        if operation == "move":
            files = self._find_files(source, filters)
            destination.mkdir(parents=True, exist_ok=True)
            moved_count = 0

            for file in files:
                try:
                    shutil.move(str(file), str(destination / file.name))
                    moved_count += 1
                except Exception:
                    pass

            return {"success": True, "result": f"Moved {moved_count} files to {destination}"}

        if operation == "copy":
            files = self._find_files(source, filters)
            destination.mkdir(parents=True, exist_ok=True)
            copied_count = 0

            for file in files:
                try:
                    shutil.copy2(str(file), str(destination / file.name))
                    copied_count += 1
                except Exception:
                    pass

            return {"success": True, "result": f"Copied {copied_count} files to {destination}"}

        if operation == "delete":
            files = self._find_files(source, filters)
            deleted_count = 0

            for file in files:
                try:
                    file.unlink()
                    deleted_count += 1
                except Exception:
                    pass

            return {"success": True, "result": f"Deleted {deleted_count} files"}

        if operation == "create":
            destination.mkdir(parents=True, exist_ok=True)
            return {"success": True, "result": f"Created folder: {destination}"}

        return {"success": False, "error": f"Unknown file operation: {operation}"}

    def _find_files(self, directory: Path, filters):
        directory = Path(directory).expanduser()
        if not directory.exists():
            return []

        extension = filters.get("extension")
        name_contains = filters.get("name_contains")

        files = []
        for file in directory.iterdir():
            if not file.is_file():
                continue
            if extension and file.suffix.lower() != str(extension).lower():
                continue
            if name_contains and str(name_contains).lower() not in file.name.lower():
                continue
            files.append(file)
        return files

    def _execute_app_control(self, action):
        operation = (action.get("action") or "").lower()
        app_name = (action.get("app_name") or "").lower()
        args = action.get("args", []) or []

        if operation == "open":
            app_map = {
                "chrome": "chrome.exe",
                "firefox": "firefox.exe",
                "edge": "msedge.exe",
                "notepad": "notepad.exe",
                "calculator": "calc.exe",
                "calc": "calc.exe",
                "vscode": "code.exe",
                "word": "winword.exe",
                "excel": "excel.exe",
                "slack": "slack.exe",
            }
            executable = app_map.get(app_name, f"{app_name}.exe")

            if args:
                subprocess.Popen([executable] + args)
            else:
                subprocess.Popen(executable)

            time.sleep(1.5)
            return {"success": True, "result": f"Opened {app_name}"}

        if operation == "close":
            subprocess.run(["taskkill", "/IM", f"{app_name}.exe", "/F"], check=True)
            return {"success": True, "result": f"Closed {app_name}"}

        return {"success": False, "error": f"Unknown app operation: {operation}"}

    def _execute_system_control(self, action):
        operation = (action.get("action") or "").lower()
        value = action.get("value")

        if operation == "volume":
            from ctypes import POINTER, cast

            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))

            val = float(value)
            val = max(0.0, min(100.0, val))
            volume.SetMasterVolumeLevelScalar(val / 100.0, None)

            return {"success": True, "result": f"Set volume to {val:.0f}%"}

        return {"success": False, "error": f"Unknown system operation: {operation}"}

    def _execute_window_control(self, action):
        operation = (action.get("action") or "").lower()
        try:
            pyautogui = _get_pyautogui()
        except Exception as e:
            return {"success": False, "error": f"pyautogui unavailable: {e}"}

        if operation == "maximize":
            pyautogui.hotkey("win", "up")
            return {"success": True, "result": "Maximized window"}

        if operation == "minimize":
            pyautogui.hotkey("win", "down")
            return {"success": True, "result": "Minimized window"}

        return {"success": False, "error": f"Unknown window operation: {operation}"}

    def _execute_input_automation(self, action):
        operation = (action.get("action") or "").lower()
        try:
            pyautogui = _get_pyautogui()
        except Exception as e:
            return {"success": False, "error": f"pyautogui unavailable: {e}"}

        if operation == "click":
            x = int(action.get("x"))
            y = int(action.get("y"))
            pyautogui.click(x, y)
            return {"success": True, "result": f"Clicked at ({x}, {y})"}

        if operation == "type":
            text = action.get("text", "")
            pyautogui.write(str(text), interval=0.05)
            return {"success": True, "result": f"Typed: {text}"}

        if operation == "hotkey":
            keys = action.get("keys", []) or []
            pyautogui.hotkey(*keys)
            return {"success": True, "result": f"Pressed: {'+'.join(keys)}"}

        if operation == "press":
            key = action.get("key")
            pyautogui.press(key)
            return {"success": True, "result": f"Pressed: {key}"}

        return {"success": False, "error": f"Unknown input operation: {operation}"}
