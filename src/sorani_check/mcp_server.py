"""MCP server: lets an AI assistant check its own Sorani against real Kurdish writing before showing it."""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .core import Corpus

SETUP_HINT = "The corpus database is missing. Ask the user to run once: sorani-check setup"


def make_server(db: str) -> FastMCP:
    mcp = FastMCP("sorani-check")
    state: dict = {}

    def corpus() -> Corpus:
        if "c" not in state:
            state["c"] = Corpus(db)
        return state["c"]

    def guarded(fn):
        try:
            return fn()
        except FileNotFoundError:
            return {"error": SETUP_HINT}

    @mcp.tool()
    def sorani_usage(phrase: str, n: int = 15) -> dict:
        """See how Kurds really use a Sorani word or phrase: its count in ~555k Sorani web pages and
        the shortest real sentences that contain it, with source URLs. Use it BEFORE writing Sorani,
        to take wording from real use instead of translating from English. Read the examples for
        the sense: a phrase can be common but mean something else."""
        return guarded(lambda: corpus().attest(phrase, max(1, min(n, 50))))

    @mcp.tool()
    def sorani_check(text: str) -> dict:
        """Check a finished Sorani line: every word and every 2- and 3-word chunk, with how often real
        Kurdish pages use it. Flags 'not found' (almost always a typo, a joined word, a Persian/Arabic
        form, or English in Kurdish letters) and 'rare'. Replace flagged parts with phrasing that is
        found, then check again. Passing does not prove the meaning or tone is right."""
        return guarded(lambda: corpus().check(text).to_dict())

    @mcp.tool()
    def sorani_attest(phrase: str, n: int = 5) -> dict:
        """Count one exact Sorani phrase in the corpus and show where it appears."""
        return guarded(lambda: corpus().attest(phrase, max(1, min(n, 50))))

    @mcp.tool()
    def sorani_scan(text: str) -> dict:
        """Check many Sorani lines at once (app strings, captions, a lesson): one line per line of
        input. Returns only the lines with words or word pairs no Kurdish page uses."""
        def run():
            rows = corpus().scan_lines(text.splitlines())
            return {"lines": len(rows), "problems": [r for r in rows if r["not_found"]]}
        return guarded(run)

    return mcp


def run(db: str) -> None:
    make_server(db).run()
