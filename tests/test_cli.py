import asyncio
import json

import pytest

from sorani_check.cli import main
from sorani_check.mcp_server import make_server


def run(capsys, *args):
    main(list(args))
    return capsys.readouterr().out


def test_cli_attest_json(db, capsys):
    out = json.loads(run(capsys, "attest", "--db", db, "--json", "قەدەمت", "خێر", "بێت"))
    assert out["count"] == 2


def test_cli_check_text(db, capsys):
    out = run(capsys, "check", "--db", db, "ئەمڕۆ هەوا زۆر خۆشە")
    assert "verdict:" in out


def test_cli_check_strict_exit(db):
    with pytest.raises(SystemExit) as e:
        main(["check", "--db", db, "--strict", "هەوا گەرمە"])
    assert e.value.code == 1


def test_cli_scan_file(db, tmp_path, capsys):
    f = tmp_path / "strings.txt"
    f.write_text("ئەمڕۆ هەوا زۆر خۆشە\nهەوا گەرمە\n", encoding="utf-8")
    out = run(capsys, "scan", "--db", db, str(f))
    assert "1 of 2 lines" in out


def test_cli_missing_db(tmp_path):
    with pytest.raises(SystemExit) as e:
        main(["check", "--db", str(tmp_path / "none.db"), "هەوا"])
    assert "sorani-check setup" in str(e.value.code)


def test_cli_info(db, capsys):
    out = json.loads(run(capsys, "info", "--db", db, "--json"))
    assert out["exists"] and out["pages"] == "5"


def _structured(res):
    # FastMCP.call_tool returns content blocks, or (blocks, structured) in newer 1.x releases
    if isinstance(res, tuple):
        res = res[1] if isinstance(res[1], dict) and res[1] else res[0]
    if isinstance(res, dict):
        return res.get("result", res)
    return json.loads(res[0].text)


def test_mcp_tools(db):
    srv = make_server(db)
    names = {t.name for t in asyncio.run(srv.list_tools())}
    assert names == {"sorani_usage", "sorani_check", "sorani_attest", "sorani_scan"}
    r = _structured(asyncio.run(srv.call_tool("sorani_attest", {"phrase": "قەدەمت خێر بێت"})))
    assert r["count"] == 2


def test_mcp_missing_db(tmp_path):
    srv = make_server(str(tmp_path / "none.db"))
    r = _structured(asyncio.run(srv.call_tool("sorani_check", {"text": "هەوا"})))
    assert "sorani-check setup" in r["error"]


def test_cli_global_options_before_command(db, capsys):
    out = json.loads(run(capsys, "--db", db, "--json", "attest", "قەدەمت", "خێر", "بێت"))
    assert out["count"] == 2


def test_cli_options_after_command(db, capsys):
    out = json.loads(run(capsys, "attest", "--json", "--db", db, "قەدەمت", "خێر", "بێت"))
    assert out["count"] == 2


def test_cli_usage_default_n(db, capsys):
    out = json.loads(run(capsys, "usage", "--db", db, "--json", "هەوا"))
    assert out["count"] == 3 and len(out["examples"]) == 3
