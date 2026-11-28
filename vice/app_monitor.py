"""Opt-in process-name monitoring with a local watchlist.

VICE records no command lines, window titles, executable paths or process
contents. Only process IDs and exact user-selected process names are inspected.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_MAX_WATCH = 50


def default_watchlist_path():
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "ViceAI" / "app_watchlist.json"
    return Path(__file__).resolve().parent.parent / "data" / "app_watchlist.json"


def _normalize_name(value):
    if not isinstance(value, str):
        raise ValueError("Process name must be text.")
    name = value.strip()
    if not _NAME.fullmatch(name):
        raise ValueError("Use a process filename such as chrome.exe (letters, digits, dot, underscore or hyphen only).")
    return name.lower()


class AppMonitor:
    def __init__(self, callback=None, watchlist_path=None, process_provider=None):
        self.path = Path(watchlist_path) if watchlist_path else default_watchlist_path()
        self.callback = callback or (lambda event: None)
        self.process_provider = process_provider or self._system_processes
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread = None
        self._interval = 5
        self._previous = None
        self._watchlist = self._load()

    @staticmethod
    def _system_processes():
        try:
            import psutil
        except ImportError as exc:
            raise RuntimeError("App monitoring requires psutil. Run install_system_extras.bat.") from exc
        rows = []
        for process in psutil.process_iter(["pid", "name"]):
            try:
                info = process.info
                pid = int(info.get("pid") or 0)
                name = str(info.get("name") or "")
                if pid > 0 and name:
                    rows.append((pid, name))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return rows

    def _load(self):
        if self.path.is_symlink():
            raise ValueError("App watchlist must not be a symbolic link.")
        if not self.path.exists():
            return set()
        if self.path.stat().st_size > 16 * 1024:
            raise ValueError("App watchlist file exceeds the 16 KB safety limit.")
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("App watchlist file is unreadable; VICE will not overwrite it.") from exc
        if not isinstance(data, dict) or data.get("format") != "vice-app-watchlist-v1" or not isinstance(data.get("processes"), list):
            raise ValueError("App watchlist file has an unsupported format.")
        names = {_normalize_name(item) for item in data["processes"]}
        if len(names) > _MAX_WATCH:
            raise ValueError("App watchlist exceeds the 50-process limit.")
        return names

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"format": "vice-app-watchlist-v1", "processes": sorted(self._watchlist)}, indent=2)
        temp = self.path.with_name(self.path.name + ".tmp")
        if temp.exists():
            raise FileExistsError("An app-watchlist staging file exists; resolve it before changing the watchlist.")
        try:
            with temp.open("x", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)

    def list_watchlist(self):
        with self._lock:
            return sorted(self._watchlist)

    def add(self, process_name):
        name = _normalize_name(process_name)
        with self._lock:
            if name in self._watchlist:
                return False
            if len(self._watchlist) >= _MAX_WATCH:
                raise ValueError("App watchlist is full (50 processes maximum).")
            previous = set(self._watchlist)
            self._watchlist.add(name)
            try:
                self._save()
            except Exception:
                self._watchlist = previous
                raise
            self._previous = None
            return True

    def remove(self, process_name):
        name = _normalize_name(process_name)
        with self._lock:
            if name not in self._watchlist:
                return False
            previous = set(self._watchlist)
            self._watchlist.remove(name)
            try:
                self._save()
            except Exception:
                self._watchlist = previous
                raise
            self._previous = None
            return True

    def running_watched(self):
        watch = set(self.list_watchlist())
        if not watch:
            return []
        rows = self.process_provider()
        return sorted(
            [(int(pid), str(name)) for pid, name in rows if str(name).lower() in watch],
            key=lambda item: (item[1].lower(), item[0])
        )

    def poll_once(self):
        watch = set(self.list_watchlist())
        current = {}
        for pid, name in self.process_provider():
            normalized = str(name).lower()
            if normalized in watch:
                current[int(pid)] = normalized
        if self._previous is None:
            self._previous = current
            return []
        events = []
        for pid, name in current.items():
            if pid not in self._previous:
                events.append({"event": "started", "pid": pid, "process": name})
        for pid, name in self._previous.items():
            if pid not in current:
                events.append({"event": "exited", "pid": pid, "process": name})
        self._previous = current
        for event in events:
            self.callback(event)
        return events

    def start(self, interval_seconds=5):
        if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, int) or not 5 <= interval_seconds <= 60:
            raise ValueError("Monitoring interval must be between 5 and 60 seconds.")
        with self._lock:
            if not self._watchlist:
                raise ValueError("Add at least one process name before starting app monitoring.")
            if self._thread and self._thread.is_alive():
                return False
            self._interval = interval_seconds
            self._stop.clear()
            self._previous = None
            self._thread = threading.Thread(target=self._run, name="VICE-AppMonitor", daemon=True)
            self._thread.start()
            return True

    def _run(self):
        while not self._stop.is_set():
            try:
                self.poll_once()
            except Exception as exc:
                self.callback({"event": "error", "pid": 0, "process": type(exc).__name__})
                self._stop.set()
                break
            self._stop.wait(self._interval)

    def stop(self):
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2)
        return True

    def is_running(self):
        return bool(self._thread and self._thread.is_alive())
