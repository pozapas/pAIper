"""pAIper desktop launcher (macOS).

Starts the Streamlit app on a private local port, opens it in the default
browser, and shows a small control window with the local model cluster status.
Closing the window (or Cmd-Q) stops the app. A second launch just reopens the
browser tab.

Bundle layout (built by desktop/mac/build_mac_app.sh):
    pAIper.app/Contents/MacOS/pAIper            shell stub
    pAIper.app/Contents/MacOS/pAIper-python     symlink -> ../Resources/runtime/bin/python3
    pAIper.app/Contents/Resources/launcher.py   this file
    pAIper.app/Contents/Resources/app/          app.py, engine/, ui/, ...
    pAIper.app/Contents/Resources/runtime/      relocatable CPython + dependencies
"""

from __future__ import annotations

import json
import os
import signal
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
STATE_DIR = Path.home() / "Library" / "Application Support" / "pAIper"
STATE_FILE = STATE_DIR / "server.json"
LOG_DIR = Path.home() / "Library" / "Logs" / "pAIper"
LOG_FILE = LOG_DIR / "pAIper.log"
EXO_APP = Path("/Applications/EXO.app")

BG, FG, MUTED, CYAN, PANEL = "#0a0e1a", "#e7ecf5", "#8a96ad", "#22d3ee", "#141b2e"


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


def _exo_url() -> str:
    """exo server root from the saved local-model registry, else the default."""
    try:
        data = json.loads((STATE_DIR / "local_models.json").read_text())
        for e in data.get("endpoints", []):
            if e.get("kind") == "exo":
                return e["base_url"].rstrip("/").removesuffix("/v1")
    except Exception:
        pass
    return "http://localhost:52415"


def _exo_summary() -> str | None:
    """One line about the exo cluster, or None when exo is not running."""
    try:
        with urllib.request.urlopen(f"{_exo_url()}/state", timeout=2) as r:
            d = json.loads(r.read())
    except Exception:
        return None
    nodes = (d.get("topology") or {}).get("nodes") or list(d.get("nodeIdentities") or {})
    ram = sum(((m.get("ramTotal") or {}).get("inBytes", 0)) for m in (d.get("nodeMemory") or {}).values())
    models = []
    for wrapper in (d.get("instances") or {}).values():
        inst = next(iter(wrapper.values()), {})
        mid = (inst.get("shardAssignments") or {}).get("modelId", "")
        if mid:
            models.append(mid.split("/")[-1])
    line = f"exo cluster: {len(nodes)} Mac(s), {ram / 1024**3:.0f} GB"
    line += f"\nLoaded: {', '.join(models)}" if models else "\nNo model loaded yet"
    return line


class Launcher:
    def __init__(self) -> None:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.port = _free_port()
        self.url = f"http://localhost:{self.port}"
        self.proc: subprocess.Popen | None = None

        self.root = tk.Tk()
        self.root.title("pAIper")
        self.root.geometry("420x230")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)
        icon = HERE / "pAIper.png"
        if icon.exists():
            try:
                self._icon = tk.PhotoImage(file=str(icon))
                self.root.iconphoto(True, self._icon)
            except tk.TclError:
                pass
        font = "Helvetica Neue"
        self.status = tk.Label(self.root, text="Starting pAIper…", fg=FG, bg=BG,
                               font=(font, 13), wraplength=380)
        self.status.pack(pady=(20, 6))
        self.cluster = tk.Label(self.root, text="Checking local models…", fg=MUTED, bg=BG,
                                font=(font, 11), wraplength=380, justify="center")
        self.cluster.pack(pady=(0, 12))

        row = tk.Frame(self.root, bg=BG)
        row.pack()
        # macOS ignores tk.Button colours, so use labels styled as buttons.
        self.open_btn = self._button(row, "Open pAIper", self.open_browser, primary=True)
        self.exo_btn = self._button(row, "exo dashboard", self.open_exo)
        self._button(row, "Quit", self.quit)
        tk.Label(self.root, text="Keep this window open while you use pAIper.\nClosing it stops the app.",
                 fg=MUTED, bg=BG, font=(font, 10)).pack(pady=(14, 0))
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.root.createcommand("tk::mac::Quit", self.quit)
        self.root.createcommand("tk::mac::ReopenApplication", self.open_browser)

    def _button(self, parent, text, cmd, primary=False):
        b = tk.Label(parent, text=text, fg=BG if primary else FG, bg=CYAN if primary else PANEL,
                     font=("Helvetica Neue", 12, "bold" if primary else "normal"),
                     padx=14, pady=7, cursor="hand2")
        b.bind("<Button-1>", lambda _e: cmd())
        b.pack(side="left", padx=5)
        return b

    # ── server ──
    def start(self) -> None:
        env = dict(os.environ)
        env.update({
            "PAIPER_DESKTOP": "1",
            "PAIPER_LOCAL_FIRST": "1",
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        })
        cmd = [
            sys.executable, "-m", "streamlit", "run", str(APP_DIR / "app.py"),
            "--server.port", str(self.port),
            "--server.address", "127.0.0.1",
            "--server.headless", "true",
            "--server.fileWatcherType", "none",
            "--global.developmentMode", "false",
            "--browser.gatherUsageStats", "false",
        ]
        log = open(LOG_FILE, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(cmd, cwd=str(APP_DIR), env=env, stdout=log, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, start_new_session=True)
        STATE_FILE.write_text(json.dumps({"port": self.port, "pid": self.proc.pid, "launcher_pid": os.getpid()}))
        threading.Thread(target=self._wait_ready, daemon=True).start()
        self._poll_cluster()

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
        self.open_browser()

    def _failed(self) -> None:
        self.status.config(text="pAIper could not start.")
        messagebox.showerror("pAIper", f"pAIper could not start.\n\nDetails were saved to:\n{LOG_FILE}")

    # ── cluster status ──
    def _poll_cluster(self) -> None:
        def work():
            summary = _exo_summary()
            if summary is None:
                text = ("exo is not running. Open EXO to use your Mac cluster, or use LM Studio / "
                        "a cloud provider." if EXO_APP.exists() else
                        "No exo cluster found. Local servers (LM Studio, mlx_lm) and cloud providers still work.")
            else:
                text = summary
            self.root.after(0, lambda: self.cluster.config(text=text))

        threading.Thread(target=work, daemon=True).start()
        self.root.after(10000, self._poll_cluster)

    # ── actions ──
    def open_browser(self) -> None:
        webbrowser.open(self.url)

    def open_exo(self) -> None:
        if _exo_summary() is None and EXO_APP.exists():
            subprocess.Popen(["open", "-a", str(EXO_APP)])
            self.cluster.config(text="Starting EXO…")
            self.root.after(6000, lambda: webbrowser.open(_exo_url()))
        else:
            webbrowser.open(_exo_url())

    def quit(self) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=8)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        try:
            STATE_FILE.unlink()
        except OSError:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.start()
        self.root.mainloop()


def main() -> None:
    port = _existing_instance()
    if port:
        webbrowser.open(f"http://localhost:{port}")
        return
    Launcher().run()


if __name__ == "__main__":
    main()
