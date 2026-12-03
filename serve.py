"""Start the MorrowWeave Agentic Dashboard.

    python serve.py                   start it and open your browser
    python serve.py --port 8841       use another port
    python serve.py --reset-demo      put Sam's demo data and vault back (your password stays)
    python serve.py --reset-password  forget the password; you pick a new one on the next visit
"""
import argparse
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mwd import server  # noqa: E402
from mwd.auth import Auth  # noqa: E402
from mwd.store import Store  # noqa: E402


def main():
    p = argparse.ArgumentParser(description="MorrowWeave Agentic Dashboard")
    p.add_argument("--port", type=int, default=8840)
    p.add_argument("--reset-demo", action="store_true")
    p.add_argument("--reset-password", action="store_true")
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args()

    if sys.version_info < (3, 9):
        sys.exit("MorrowWeave needs Python 3.9 or newer.")
    store = Store(Path(__file__).resolve().parent)
    if a.reset_demo:
        store.reset_demo()
        print("Demo data and vault put back.")
    store.ensure_seeded()
    from mwd import ambient
    ambient.import_all(store)
    if a.reset_password:
        Auth(store).reset()
        print("Password forgotten. Pick a new one in the browser.")

    httpd = server.make_server(store, "127.0.0.1", a.port)
    url = "http://127.0.0.1:%d/" % httpd.server_address[1]
    print("MorrowWeave is running at %s (this PC only). Press Ctrl+C to stop." % url)
    if not a.no_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
