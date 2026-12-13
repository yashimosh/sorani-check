"""Core: normalise Sorani text, build the corpus database, count and find real use.

The corpus is FineWeb-2 `ckb_Arab` (about 555,000 Sorani web pages). A phrase that Kurds
really write shows up in it many times; a phrase made by translating English usually does not.
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from urllib.parse import unquote

# A word seen fewer times than this is flagged "rare"; 0 is "not found".
RARE_WORD = 20
# A 2- or 3-word chunk seen fewer times than this is flagged "rare".
RARE_CHUNK = 3

# One spelling for the many ways Sorani is typed online (Arabic/Persian keyboards, old fonts).
_MAP = str.maketrans({
    "ي": "ی", "ى": "ی", "ك": "ک", "ة": "ە", "ۀ": "ە", "ھ": "ه",
    "ـ": None, "‍": None, "ً": None, "ٌ": None, "ٍ": None,
    "َ": None, "ُ": None, "ِ": None, "ّ": None, "ْ": None,
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4", "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
})

# Letters only: the Arabic block minus its punctuation (، ؛ ؟ ٪ ۔ and friends).
WORD = re.compile("[ؠ-ي٠-٩ٮ-ۓە-ۿݐ-ݿ]+")
# Clause breaks: punctuation, quotes, brackets, dashes. Chunks never cross these.
CLAUSE = re.compile("\\{[^}]*\\}|[{}،؛؟.!?,:;«»\"()\\[\\]…–—-]+")
SPLIT = re.compile(r"(?<=[.!?؟])\s+|\n+")


def norm(s: str) -> str:
    """Fold keyboard variants to standard Sorani letters and tidy spaces."""
    s = s.translate(_MAP)
    s = re.sub("ه‌", "ە", s)  # old typing: ha + ZWNJ = ە
    s = s.replace("‌", "")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def words(s: str) -> list[str]:
    return WORD.findall(norm(s))


def clauses(s: str) -> list[list[str]]:
    return [w for w in (words(c) for c in CLAUSE.split(norm(s))) if w]


def build(parquet: str, db: str, progress: bool = True) -> dict:
    """Build the SQLite database (FTS5 sentence index + word counts) from a FineWeb-2 parquet file."""
    import pyarrow.parquet as pq

    if os.path.exists(db):
        raise FileExistsError(f"{db} exists; remove it first")
    os.makedirs(os.path.dirname(os.path.abspath(db)), exist_ok=True)
    tmp = db + ".part"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE doc(id INTEGER PRIMARY KEY, url TEXT);
        CREATE VIRTUAL TABLE s USING fts5(text, doc UNINDEXED, tokenize='unicode61 remove_diacritics 0');
        CREATE TABLE w(word TEXT PRIMARY KEY, n INTEGER) WITHOUT ROWID;
        CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
    """)
    freq: dict[str, int] = {}
    did = ns = 0
    for batch in pq.ParquetFile(parquet).iter_batches(batch_size=2000, columns=["text", "url"]):
        docs, sents = [], []
        for r in batch.to_pylist():
            did += 1
            docs.append((did, r["url"]))
            seen = set()
            for raw in SPLIT.split(r["text"] or ""):
                t = norm(raw)
                ws = WORD.findall(t)
                if not (3 <= len(ws) <= 60) or t in seen:
                    continue
                if sum(len(x) for x in ws) < 0.6 * len(re.sub(r"\s", "", t)):
                    continue  # mostly digits, Latin or symbols
                seen.add(t)
                sents.append((t, did))
                for x in ws:
                    freq[x] = freq.get(x, 0) + 1
        con.executemany("INSERT INTO doc VALUES(?,?)", docs)
        con.executemany("INSERT INTO s(text, doc) VALUES(?,?)", sents)
        ns += len(sents)
        if progress:
            print(f"\r  {did:,} pages, {ns:,} sentences", end="", file=sys.stderr, flush=True)
    con.executemany("INSERT INTO w VALUES(?,?)", freq.items())
    stats = {"pages": did, "sentences": ns, "words": len(freq), "source": os.path.basename(parquet)}
    con.executemany("INSERT INTO meta VALUES(?,?)", [(k, str(v)) for k, v in stats.items()])
    con.execute("INSERT INTO s(s) VALUES('optimize')")
    con.commit()
    con.close()
    os.replace(tmp, db)
    if progress:
        print(file=sys.stderr)
    return stats


@dataclass
class Count:
    text: str
    count: int
    flag: str = ""  # "", "rare", "not found"


@dataclass
class CheckResult:
    text: str
    words: list[Count] = field(default_factory=list)
    chunks2: list[Count] = field(default_factory=list)
    chunks3: list[Count] = field(default_factory=list)
    whole: int | None = None

    @property
    def flagged(self) -> list[str]:
        return [c.text for c in self.words + self.chunks2 + self.chunks3 if c.flag]

    def to_dict(self) -> dict:
        def rows(cs):
            return [{"text": c.text, "count": c.count, "flag": c.flag} for c in cs]
        return {"text": self.text, "words": rows(self.words), "chunks2": rows(self.chunks2),
                "chunks3": rows(self.chunks3), "whole_line": self.whole, "flagged": self.flagged,
                "verdict": "check these: " + " | ".join(self.flagged) if self.flagged
                else "every word and chunk is in real use"}


def _flag(n: int, rare: int) -> str:
    return "not found" if n == 0 else ("rare" if n < rare else "")


class Corpus:
    """Read-only view of a built database."""

    def __init__(self, db: str):
        if not os.path.exists(db):
            raise FileNotFoundError(f"no corpus database at {db}; run: sorani-check setup")
        self.db = db
        self.con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, check_same_thread=False)

    def info(self) -> dict:
        try:
            return dict(self.con.execute("SELECT k, v FROM meta").fetchall())
        except sqlite3.OperationalError:  # databases built by the original ku.py have no meta table
            return {}

    @staticmethod
    def _phrase(ws: list[str]) -> str:
        return '"' + " ".join(ws) + '"'

    def count(self, ws: list[str]) -> int:
        if not ws:
            return 0
        if len(ws) == 1:
            r = self.con.execute("SELECT n FROM w WHERE word=?", (ws[0],)).fetchone()
            return r[0] if r else 0
        return self.con.execute("SELECT count(*) FROM s WHERE s MATCH ?", (self._phrase(ws),)).fetchone()[0]

    def examples(self, ws: list[str], n: int = 5) -> list[dict]:
        if not ws:
            return []
        q = """SELECT s.text, doc.url FROM s JOIN doc ON doc.id = s.doc
               WHERE s MATCH ? ORDER BY length(s.text) LIMIT ?"""
        rows = self.con.execute(q, (self._phrase(ws), n)).fetchall()
        return [{"text": t, "url": unquote(u or "")} for t, u in rows]

    def attest(self, text: str, n: int = 5) -> dict:
        """How often the exact phrase appears, with the shortest real sentences that contain it."""
        ws = words(text)
        return {"phrase": " ".join(ws), "count": self.count(ws), "examples": self.examples(ws, n)}

    def check(self, text: str) -> CheckResult:
        """Every word, then every 2- and 3-word chunk inside each clause, with counts and flags."""
        res = CheckResult(text=norm(text))
        ws = words(text)
        for x in ws:
            c = self.count([x])
            res.words.append(Count(x, c, _flag(c, RARE_WORD)))
        cls = clauses(text)
        for k, out in ((2, res.chunks2), (3, res.chunks3)):
            for cl in cls:
                for i in range(len(cl) - k + 1):
                    ch = cl[i:i + k]
                    c = self.count(ch)
                    out.append(Count(" ".join(ch), c, _flag(c, RARE_CHUNK)))
        if len(ws) > 3:
            res.whole = self.count(ws)
        return res

    def scan_lines(self, lines: list[str]) -> list[dict]:
        """For each line with Sorani in it: the words and word pairs no page in the corpus uses."""
        out = []
        for ln in lines:
            if not WORD.search(ln):
                continue
            flags = [x for x in words(ln) if self.count([x]) == 0]
            for cl in clauses(ln):
                flags += [" ".join(cl[i:i + 2]) for i in range(len(cl) - 1) if self.count(cl[i:i + 2]) == 0]
            out.append({"line": norm(ln), "not_found": flags})
        return out
