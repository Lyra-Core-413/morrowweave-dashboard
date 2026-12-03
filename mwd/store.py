"""Where everything is kept: JSON files in data/ and Markdown notes in vault/.

On the first run both are copied from demo/. Dates in the demo are written relative to today
({{day+0}} in text, DAY-1 in a file name), so the demo always looks like it is happening now.
"""
import datetime as dt
import json
import os
import re
import shutil
import tempfile
import threading
from pathlib import Path

TOKEN = re.compile(r"\{\{day([+-]\d+)\}\}")
NAME_TOKEN = re.compile(r"DAY([+-]\d+)")
KEEP_ON_RESET = {"auth.json"}


def _shift(today, n):
    return (today + dt.timedelta(days=int(n))).isoformat()


def fill_dates(text, today):
    return TOKEN.sub(lambda m: _shift(today, m.group(1)), text)


def fill_name(name, today):
    return NAME_TOKEN.sub(lambda m: _shift(today, m.group(1)), name)


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.data = self.root / "data"
        self.vault = self.root / "vault"
        self.demo = self.root / "demo"
        self.inbox = self.root / "inbox" / "ambient"
        self.lock = threading.RLock()

    # -- seeding ------------------------------------------------------------
    def ensure_seeded(self, today=None):
        today = today or dt.date.today()
        with self.lock:
            self.data.mkdir(parents=True, exist_ok=True)
            for src in sorted((self.demo / "data").glob("*.json")):
                dest = self.data / src.name
                if not dest.exists():
                    dest.write_text(fill_dates(src.read_text(encoding="utf-8"), today), encoding="utf-8")
            if not self.vault.exists():
                self._copy_tree(self.demo / "vault", self.vault, today)
            if not self.inbox.exists() and (self.demo / "ambient").exists():
                self._copy_tree(self.demo / "ambient", self.inbox, today)

    def _copy_tree(self, src_root, dest_root, today):
        dest_root.mkdir(parents=True, exist_ok=True)
        for src in sorted(src_root.rglob("*")):
            rel = src.relative_to(src_root)
            dest = dest_root / Path(*[fill_name(p, today) for p in rel.parts])
            if src.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(fill_dates(src.read_text(encoding="utf-8"), today), encoding="utf-8")

    def reset_demo(self, today=None):
        with self.lock:
            if self.data.exists():
                for f in self.data.iterdir():
                    if f.name not in KEEP_ON_RESET and f.is_file():
                        f.unlink()
            for folder in (self.vault, self.inbox):
                if folder.exists():
                    shutil.rmtree(folder)
            self.ensure_seeded(today=today)

    # -- JSON ---------------------------------------------------------------
    def _path(self, name):
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", name):
            raise ValueError("bad store name")
        return self.data / (name + ".json")

    def read(self, name, default=None):
        with self.lock:
            p = self._path(name)
            if not p.exists():
                return default
            return json.loads(p.read_text(encoding="utf-8"))

    def write(self, name, obj):
        with self.lock:
            p = self._path(name)
            p.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(obj, f, indent=2, ensure_ascii=False)
            os.replace(tmp, p)
