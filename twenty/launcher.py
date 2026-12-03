"""Starts the installed game: the backend (which also serves the built page) and the player's browser.

    python -m twenty.launcher          (from source, after `npm run generate` in frontend/)

The game always tries the same address, http://127.0.0.1:8401, because the browser keeps the login per
address. If that port is taken by something else, the next free port is used. If the game is already
running, this just opens the browser again.

A small window says the game is running; closing it stops the game. Without a desktop (no Tk), the
console says the same and Ctrl+C stops it.
"""

import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

FIRST_PORT = 8401
HOST = "127.0.0.1"


def game_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/api/health", timeout=1) as reply:
            return json.load(reply).get("ok") is True
    except (OSError, ValueError):
        return False


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((HOST, port))
            return True
        except OSError:
            return False


def pick_port() -> tuple[int, bool]:
    """(port, already_running)."""
    for port in range(FIRST_PORT, FIRST_PORT + 50):
        if game_running(port):
            return port, True
        if port_free(port):
            return port, False
    raise SystemExit("No free port between 8401 and 8450.")


def wait_until_up(port: int, seconds: float = 60) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if game_running(port):
            return True
        time.sleep(0.25)
    return False


def window(url: str, stop) -> None:
    """A small 'the game is running' window. Returns when it is closed."""
    import tkinter as tk

    root = tk.Tk()
    root.title("Twenty Questions")
    root.geometry("360x150")
    root.resizable(False, False)
    tk.Label(root, text="Twenty Questions is running.", font=("Segoe UI", 12, "bold")).pack(pady=(18, 4))
    tk.Label(root, text=url, fg="#555").pack()
    row = tk.Frame(root)
    row.pack(pady=14)
    tk.Button(row, text="Open the game", command=lambda: webbrowser.open(url)).pack(side="left", padx=6)
    tk.Button(row, text="Stop the game", command=root.destroy).pack(side="left", padx=6)
    tk.Label(root, text="Close this window to stop the game.", fg="#777", font=("Segoe UI", 8)).pack()
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
    stop()


def quiet_log() -> None:
    """The Windows game has no console (sys.stdout is None): send messages to game.log in the data folder."""
    if sys.stdout is None or sys.stderr is None:
        # before twenty.settings is imported, so its log handler writes to this file (same folder as settings.data_dir)
        from pathlib import Path
        folder = Path(os.environ.get("TWENTY_DATA_DIR") or
                      (Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "TwentyQuestions"
                       if sys.platform == "win32" else
                       Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "twenty-questions"))
        folder.mkdir(parents=True, exist_ok=True)
        log = open(folder / "game.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def main() -> None:
    quiet_log()
    port, running = pick_port()
    url = f"http://localhost:{port}"
    if running:
        webbrowser.open(url)
        return

    # Settings are read when the backend module loads, so set the address first (used in e-mails).
    os.environ["FRONTEND_URL"] = url
    import uvicorn
    from twenty import settings
    from twenty.api import app

    if not (settings.web_dir() / "index.html").exists():
        print("The game page has not been built. Run `npm run generate` in frontend/ first.", file=sys.stderr)

    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    if not wait_until_up(port):
        raise SystemExit("The game did not start. See the messages above.")
    webbrowser.open(url)

    def stop():
        server.should_exit = True
        thread.join(timeout=10)

    try:
        window(url, stop)
    except Exception:  # no desktop / no Tk: stay in the console
        print(f"Twenty Questions is running at {url}  (press Ctrl+C to stop)")
        try:
            while thread.is_alive():
                thread.join(0.5)
        except KeyboardInterrupt:
            stop()


if __name__ == "__main__":
    main()
