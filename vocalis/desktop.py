"""Desktop window mode: the same app, but in its own window (no browser, no address bar)."""
import os
import socket
import threading
import time
import urllib.request
import webbrowser

from .config import get_settings


def _free_port(preferred: int) -> int:
    for p in (preferred, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("No free network port on this computer.")


def _wait_ready(url: str, seconds: float = 40.0) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url + "/api/info", timeout=1).read(1)
            return True
        except Exception:
            time.sleep(0.25)
    return False


def run_window() -> int:
    import uvicorn

    from .engines import get_registry
    from .server import create_app

    s = get_settings()
    port = _free_port(s.port)
    url = f"http://127.0.0.1:{port}"
    reg = get_registry()
    print(f"Vocalis - engines: {', '.join(reg.engines) or 'none'} - {len(reg.voices)} voices")

    server = uvicorn.Server(uvicorn.Config(create_app(), host=s.host, port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    if not _wait_ready(url):
        print("The program could not start its engine. Run  python -m vocalis selftest  to see why.")
        return 1

    try:
        import webview
    except Exception:
        print("pywebview is not installed, so opening your browser instead.")
        webbrowser.open(url)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0

    try:
        try:
            webview.settings["ALLOW_DOWNLOADS"] = True   # lets the Download button save a file
        except Exception:
            pass
        webview.create_window("Vocalis", url, width=1080, height=860, min_size=(760, 600))
        webview.start()                                  # blocks until the window is closed
    except Exception as e:
        print(f"Could not open a window ({e}); opening your browser instead.")
        webbrowser.open(url)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0
    os._exit(0)                                          # drops everything held in memory
