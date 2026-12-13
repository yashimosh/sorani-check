import pytest

from sorani_check import Corpus, build, clauses, norm, words


def test_norm_folds_keyboard_variants():
    assert norm("كتێبێكی") == "کتێبێکی"          # Arabic kaf -> Kurdish ک
    assert norm("علي") == "علی"                   # Arabic yeh -> ی
    assert norm("خانه‌") == "خانە"           # ha + ZWNJ -> ە
    assert norm("١٢٣ ۴۵") == "123 45"
    assert norm("  زۆر   خۆشە  ") == "زۆر خۆشە"


def test_words_and_clauses():
    assert words("ئەمڕۆ، هەوا خۆشە!") == ["ئەمڕۆ", "هەوا", "خۆشە"]
    assert clauses("ئەمڕۆ هەوا، زۆر خۆشە") == [["ئەمڕۆ", "هەوا"], ["زۆر", "خۆشە"]]


def test_build_stats(db):
    info = Corpus(db).info()
    assert info["pages"] == "5"
    assert int(info["sentences"]) == 7  # 2+2+2+1; the Latin page is dropped


def test_build_refuses_overwrite(db, tmp_path):
    with pytest.raises(FileExistsError):
        build("unused.parquet", db, progress=False)


def test_missing_db(tmp_path):
    with pytest.raises(FileNotFoundError):
        Corpus(str(tmp_path / "nope.db"))


def test_count_word_and_phrase(db):
    c = Corpus(db)
    assert c.count(["هەوا"]) == 3
    assert c.count(["قەدەمت", "خێر", "بێت"]) == 2
    assert c.count(["کتێبێکی"]) == 1               # indexed after folding ك
    assert c.count(["نەبوو"]) == 0


def test_attest_examples_shortest_first(db):
    r = Corpus(db).attest("قەدەمت خێر بێت", n=5)
    assert r["count"] == 2
    assert [e["url"] for e in r["examples"]][0] == "https://b.example/2"
    assert len(r["examples"][0]["text"]) <= len(r["examples"][1]["text"])


def test_check_flags(db):
    d = Corpus(db).check("ئەمڕۆ هەوا زۆر گەرمە").to_dict()
    flags = {w["text"]: w["flag"] for w in d["words"]}
    assert flags["گەرمە"] == "not found"
    assert flags["هەوا"] == "rare"                 # 3 < 20 in this tiny corpus
    assert "هەوا زۆر" in [c["text"] for c in d["chunks2"]]
    assert d["whole_line"] == 0
    assert "گەرمە" in d["flagged"]


def test_scan_lines(db):
    rows = Corpus(db).scan_lines(["ئەمڕۆ هەوا زۆر خۆشە", "english only", "هەوا گەرمە"])
    assert len(rows) == 2                          # the Latin line is skipped
    assert rows[0]["not_found"] == []
    assert "گەرمە" in rows[1]["not_found"]
