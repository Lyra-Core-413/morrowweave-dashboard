"""Shared test setup: a fresh copy of the app's folder layout, seeded from the real demo data."""
import datetime as dt
import shutil
import tempfile
from pathlib import Path

from mwd.store import Store

ROOT = Path(__file__).resolve().parent.parent
TODAY = dt.date(2026, 12, 2)


def fresh_store(today=TODAY):
    tmp = Path(tempfile.mkdtemp(prefix="mwd-test-"))
    shutil.copytree(ROOT / "demo", tmp / "demo")
    store = Store(tmp)
    store.ensure_seeded(today=today)
    return store


def cleanup(store):
    shutil.rmtree(store.root, ignore_errors=True)
