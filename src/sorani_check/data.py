"""Where the database lives, and fetching the corpus from Hugging Face."""
from __future__ import annotations

import os
import sys
import urllib.request

BASE = "https://huggingface.co/datasets/HuggingFaceFW/fineweb-2/resolve/main/data/ckb_Arab"
SOURCES = {
    # name: (url, approximate size in bytes)
    "full": (f"{BASE}/train/000_00000.parquet", 821_927_108),    # ~555k pages
    "sample": (f"{BASE}/test/000_00000.parquet", 9_213_678),     # small held-out split, for trying it out
}


def data_dir() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "sorani-check")


def default_db() -> str:
    return os.path.expanduser(os.environ.get("SORANI_CHECK_DB") or os.path.join(data_dir(), "sorani.db"))


def download(url: str, dest: str, progress: bool = True) -> str:
    """Download with resume: a partial file is continued, not restarted."""
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    req = urllib.request.Request(url, headers={"User-Agent": "sorani-check"})
    if have:
        req.add_header("Range", f"bytes={have}-")
    with urllib.request.urlopen(req, timeout=60) as r:
        if have and r.status != 206:  # server ignored the range: start over
            have = 0
        total = have + int(r.headers.get("Content-Length") or 0)
        with open(part, "ab" if have else "wb") as f:
            got = have
            while True:
                buf = r.read(1 << 20)
                if not buf:
                    break
                f.write(buf)
                got += len(buf)
                if progress and total:
                    print(f"\r  {got / 1e6:,.0f} / {total / 1e6:,.0f} MB", end="", file=sys.stderr, flush=True)
    if progress:
        print(file=sys.stderr)
    os.replace(part, dest)
    return dest
