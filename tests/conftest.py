import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from sorani_check import build

PAGES = [
    ("https://a.example/1", "ئەمڕۆ هەوا زۆر خۆشە. من دەچم بۆ بازاڕ لەگەڵ هاوڕێکانم."),
    ("https://b.example/2", "ئەمڕۆ هەوا زۆر ساردە. قەدەمت خێر بێت بۆ ماڵی ئێمە."),
    ("https://c.example/3", "قەدەمت خێر بێت هاوڕێی خۆشەویست. ئەمڕۆ هەوا زۆر خۆشە و ئاسمان شینە."),
    # Arabic-keyboard spelling: must be folded to standard letters when indexed
    ("https://d.example/4", "كتێبێكی باش دەخوێنمەوە لە ماڵەوە."),
    # mostly Latin: dropped
    ("https://e.example/5", "hello world this is english text only here"),
]


@pytest.fixture(scope="session")
def db(tmp_path_factory):
    d = tmp_path_factory.mktemp("corpus")
    pq.write_table(pa.table({"text": [t for _, t in PAGES], "url": [u for u, _ in PAGES]}), d / "mini.parquet")
    path = str(d / "mini.db")
    build(str(d / "mini.parquet"), path, progress=False)
    return path
