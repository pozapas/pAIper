"""pAIper desktop launcher (Windows).

Starts the Streamlit app on a private local port, opens it in the default
browser, and shows a small window with "Open pAIper" / "Quit". Closing the
window stops the app. A second launch just reopens the browser tab.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import messagebox

HERE = Path(__file__).resolve().parent
APP_DIR = HERE / "app"
PYTHON = HERE / "runtime" / "python.exe"
STATE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "pAIper"
STATE_FILE = STATE_DIR / "server.json"
LOG_FILE = STATE_DIR / "pAIper.log"
CREATE_NO_WINDOW = 0x08000000


def _healthy(port: int, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _free_port() -> int:
    for port in range(8601, 8700):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _existing_instance() -> int | None:
    try:
        port = int(json.loads(STATE_FILE.read_text())["port"])
    except Exception:
        return None
    return port if _healthy(port) else None


class Launcher:
    def __init__(self) -> None:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.port = _free_port()
        self.url = f"http://localhost:{self.port}"
        self.proc: subprocess.Popen | None = None
        self.opened = False

        self.root = tk.Tk()
        self.root.title("pAIper")
        self.root.geometry("380x170")
        self.root.resizable(False, False)
        self.root.configure(bg="#0a0e1a")
        ico = HERE / "paiper.ico"
        if ico.exists():
            try:
                self.root.iconbitmap(str(ico))
            except tk.TclError:
                pass
        self.status = tk.Label(
            self.root, text="Starting pAIper…  (first start can take ~20 seconds)",
            fg="#e7ecf5", bg="#0a0e1a", font=("Segoe UI", 10), wraplength=340,
        )
        self.status.pack(pady=(22, 14))
        row = tk.Frame(self.root, bg="#0a0e1a")
        row.pack()
        self.open_btn = tk.Button(
            row, text="Open pAIper", width=14, state="disabled", command=self.open_browser,
            bg="#22d3ee", fg="#0a0e1a", activebackground="#67e8f9", relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        self.open_btn.pack(side="left", padx=6)
        tk.Button(
            row, text="Quit pAIper", width=14, command=self.quit,
            bg="#141b2e", fg="#e7ecf5", activebackground="#1f2a44", relief="flat",
            font=("Segoe UI", 10),
        ).pack(side="left", padx=6)
        tk.Label(
            self.root, text="Keep this window open while you use pAIper.\nClosing it stops the app.",
            fg="#8a96ad", bg="#0a0e1a", font=("Segoe UI", 8),
        ).pack(pady=(14, 0))
        self.root.protocol("WM_DELETE_WINDOW", self.quit)

    def start(self) -> None:
        env = dict(os.environ)
        env.update({
            "PAIPER_DESKTOP": "1",
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        })
        cmd = [
            str(PYTHON), "-m", "streamlit", "run", str(APP_DIR / "app.py"),
            "--server.port", str(self.port),
            "--server.address", "127.0.0.1",
            "--server.headless", "true",
            "--server.fileWatcherType", "none",
            "--global.developmentMode", "false",
            "--browser.gatherUsageStats", "false",
        ]
        log = open(LOG_FILE, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(
            cmd, cwd=str(APP_DIR), env=env, stdout=log, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW,
        )
        STATE_FILE.write_text(json.dumps({"port": self.port, "pid": self.proc.pid, "launcher_pid": os.getpid()}))
        threading.Thread(target=self._wait_ready, daemon=True).start()

    def _wait_ready(self) -> None:
        deadline = time.time() + 180
        while time.time() < deadline:
            if self.proc and self.proc.poll() is not None:
                self.root.after(0, self._failed)
                return
            if _healthy(self.port):
                self.root.after(0, self._ready)
                return
            time.sleep(0.5)
        self.root.after(0, self._failed)

    def _ready(self) -> None:
        self.status.config(text="pAIper is running in your web browser.")
        self.open_btn.config(state="normal")
        self.open_browser()

    def _failed(self) -> None:
        self.status.config(text="pAIper could not start.")
        messagebox.showerror(
            "pAIper",
            f"pAIper could not start.\n\nDetails were saved to:\n{LOG_FILE}",
        )

    def open_browser(self) -> None:
        webbrowser.open(self.url)

    def quit(self) -> None:
        if self.proc and self.proc.poll() is None:
            subprocess.run(
                ["taskkill", "/PID", str(self.proc.pid), "/T", "/F"],
                capture_output=True, creationflags=CREATE_NO_WINDOW,
            )
        try:
            STATE_FILE.unlink()
        except OSError:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.start()
        self.root.mainloop()


def stop_running() -> None:
    """Used by the uninstaller: stop a running pAIper server, if any."""
    try:
        state = json.loads(STATE_FILE.read_text())
    except Exception:
        return
    pids = [int(p) for p in (state.get("pid"), state.get("launcher_pid")) if p]
    for pid in pids:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True, creationflags=CREATE_NO_WINDOW)
    # Wait until the processes are really gone so the uninstaller can delete their files.
    deadline = time.time() + 15
    while time.time() < deadline:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                             creationflags=CREATE_NO_WINDOW).stdout
        if not any(f'"{pid}"' in out for pid in pids):
            break
        time.sleep(0.5)
    time.sleep(1)
    try:
        STATE_FILE.unlink()
    except OSError:
        pass


def main() -> None:
    if "--stop" in sys.argv:
        stop_running()
        if "--forget-keys" in sys.argv:
            sys.path.insert(0, str(APP_DIR))
            try:
                import desktop_settings as DS

                for name in DS.KNOWN_KEYS:
                    DS.forget_key(name)
            except Exception:
                pass
        return
    port = _existing_instance()
    if port:
        webbrowser.open(f"http://localhost:{port}")
        return
    Launcher().run()


if __name__ == "__main__":
    main()
