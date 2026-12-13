"""sorani-check command line."""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__
from .core import Corpus, build
from .data import SOURCES, data_dir, default_db, download

EPILOG = """examples:
  sorani-check setup                      download the corpus (~820 MB) and build the database (once)
  sorani-check usage "چاو"                 how a word or phrase is really used
  sorani-check check "چاوم لێتە."          every word and 2/3-word chunk, with counts
  sorani-check attest "قەدەمت خێر بێت"     count one exact phrase, with real examples
  sorani-check scan strings.txt           every Sorani line of a file; prints only the problems
  sorani-check mcp                        run as an MCP server (stdio) for AI assistants
"""


def _out(args, obj, text_fn):
    if args.json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        text_fn(obj)


def _corpus(args) -> Corpus:
    try:
        return Corpus(args.db)
    except FileNotFoundError as e:
        sys.exit(str(e))


def cmd_setup(args):
    url, size = SOURCES["sample" if args.sample else "full"]
    if os.path.exists(args.db):
        sys.exit(f"{args.db} already exists. Remove it to rebuild.")
    parquet = os.path.join(data_dir(), os.path.basename(os.path.dirname(url)) + ".parquet")
    print(f"Downloading FineWeb-2 ckb_Arab ({'sample' if args.sample else 'full'}, ~{size / 1e6:,.0f} MB)", file=sys.stderr)
    download(url, parquet)
    print("Building the database (the full corpus takes about 10-20 minutes)", file=sys.stderr)
    stats = build(parquet, args.db)
    if not args.keep:
        os.remove(parquet)
    print(f"Ready: {stats['pages']:,} pages, {stats['sentences']:,} sentences, {stats['words']:,} distinct words -> {args.db}")


def cmd_build(args):
    try:
        stats = build(args.parquet, args.db)
    except FileExistsError as e:
        sys.exit(str(e))
    print(f"Ready: {stats['pages']:,} pages, {stats['sentences']:,} sentences -> {args.db}")


def _print_attest(r):
    print(f"{r['phrase']}  ->  {r['count']:,} sentences")
    for e in r["examples"]:
        print(f"  - {e['text']}\n    {e['url']}")


def cmd_attest(args):
    r = _corpus(args).attest(" ".join(args.text), args.n)
    _out(args, r, _print_attest)


def _print_check(d):
    print("words:")
    for c in d["words"]:
        print(f"  {c['count']:>9,}  {c['text']}  {c['flag'].upper() if c['flag'] == 'not found' else c['flag']}")
    for k in ("chunks2", "chunks3"):
        if d[k]:
            print(f"{k[-1]}-word chunks (inside each clause):")
            for c in d[k]:
                print(f"  {c['count']:>9,}  {c['text']}  {c['flag'].upper() if c['flag'] == 'not found' else c['flag']}")
    if d["whole_line"] is not None:
        print(f"whole line: {d['whole_line']:,}")
    print("verdict:", d["verdict"])


def cmd_check(args):
    r = _corpus(args).check(" ".join(args.text))
    _out(args, r.to_dict(), _print_check)
    if args.strict and r.flagged:
        sys.exit(1)


def cmd_scan(args):
    src = sys.stdin if args.file == "-" else open(args.file, encoding="utf-8")
    lines = src.read().splitlines()
    rows = _corpus(args).scan_lines(lines[: args.limit] if args.limit else lines)
    bad = [r for r in rows if r["not_found"]]

    def show(_):
        for r in bad:
            print(f"- {r['line'][:120]}\n    not found: {' | '.join(r['not_found'])}")
        print(f"{len(bad)} of {len(rows)} lines have words or pairs no Kurdish page uses")

    _out(args, {"lines": len(rows), "problems": bad}, show)
    if args.strict and bad:
        sys.exit(1)


def cmd_info(args):
    d = {"version": __version__, "database": args.db, "exists": os.path.exists(args.db)}
    if d["exists"]:
        d["size_mb"] = round(os.path.getsize(args.db) / 1e6)
        d.update(_corpus(args).info())
    _out(args, d, lambda x: print("\n".join(f"{k}: {v}" for k, v in x.items())))


def cmd_mcp(args):
    from .mcp_server import run
    run(args.db)


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default=argparse.SUPPRESS,
                        help="database path (default: ~/.local/share/sorani-check/sorani.db; env SORANI_CHECK_DB)")
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="machine-readable output")

    p = argparse.ArgumentParser(prog="sorani-check", parents=[common], epilog=EPILOG,
                                formatter_class=argparse.RawDescriptionHelpFormatter,
                                description="Check Sorani Kurdish text against how Kurds actually write it.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup", parents=[common], help="download the corpus and build the database")
    s.add_argument("--sample", action="store_true", help="small 9 MB sample instead of the full corpus")
    s.add_argument("--keep", action="store_true", help="keep the downloaded parquet file")
    s.set_defaults(fn=cmd_setup)

    s = sub.add_parser("build", parents=[common], help="build the database from a parquet file you already have")
    s.add_argument("parquet")
    s.set_defaults(fn=cmd_build)

    for name, n, hlp in (("attest", 5, "count one exact phrase, with real examples"),
                         ("usage", 15, "examples of a word or phrase in use")):
        s = sub.add_parser(name, parents=[common], help=hlp)
        s.add_argument("text", nargs="+")
        s.add_argument("-n", type=int, default=n, help="number of examples (default: %(default)s)")
        s.set_defaults(fn=cmd_attest)

    s = sub.add_parser("check", parents=[common], help="every word and 2/3-word chunk, with counts")
    s.add_argument("text", nargs="+")
    s.add_argument("--strict", action="store_true", help="exit 1 if anything is rare or not found")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("scan", parents=[common], help="check every Sorani line of a file ('-' = stdin)")
    s.add_argument("file")
    s.add_argument("--limit", type=int, default=0, help="only the first N lines")
    s.add_argument("--strict", action="store_true", help="exit 1 if any line has a problem (for CI)")
    s.set_defaults(fn=cmd_scan)

    sub.add_parser("info", parents=[common], help="database location and size").set_defaults(fn=cmd_info)
    sub.add_parser("mcp", parents=[common], help="run as an MCP server over stdio").set_defaults(fn=cmd_mcp)

    args = p.parse_args(argv)
    args.db = os.path.expanduser(getattr(args, "db", None) or default_db())
    args.json = getattr(args, "json", False)
    args.fn(args)


if __name__ == "__main__":
    main()
