# sorani-check

[![CI](https://github.com/yashimosh/sorani-check/actions/workflows/ci.yml/badge.svg)](https://github.com/yashimosh/sorani-check/actions/workflows/ci.yml)
[![license: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

**Check Sorani Kurdish (Central Kurdish, `ckb`) against how Kurds actually write it.** A command-line tool and an [MCP](https://modelcontextprotocol.io) server that look up any word or phrase in about **555,000 real Sorani web pages** (9 million sentences) and tell you whether people really use it, with real example sentences and their sources.

Machine-translated and AI-written Sorani reads as foreign at once: English ideas in Kurdish words, phrases nobody says, Persian or Arabic forms, spelling from the wrong keyboard. Spell checkers do not catch this, because every word is spelled correctly. Real use does catch it: a phrase Kurds say shows up in their writing many times, and a phrase built by translating English usually shows up nowhere.

```text
$ sorani-check check "ئەمە کاتێکی گەورەیە بۆ دەستپێکردن"       # "this is a great time to start", word for word
words:
    106,016  ئەمە
     10,171  کاتێکی
     10,062  گەورەیە
  2,644,741  بۆ
        506  دەستپێکردن
2-word chunks (inside each clause):
         51  ئەمە کاتێکی
          0  کاتێکی گەورەیە  NOT FOUND
      1,102  گەورەیە بۆ
        133  بۆ دەستپێکردن
...
verdict: check these: کاتێکی گەورەیە | ئەمە کاتێکی گەورەیە | ...
```

Every word is common; the pair "great time" (کاتێکی گەورەیە) appears in no Kurdish sentence at all. That is the English idiom showing through.

No API keys, no account, nothing leaves your machine after the one-time download.

## Install

Requires Python 3.10+.

```bash
pipx install git+https://github.com/yashimosh/sorani-check@v0.1.0   # or: uv tool install git+https://github.com/yashimosh/sorani-check@v0.1.0
sorani-check setup             # once: downloads the corpus (~820 MB) and builds the database (~3.3 GB)
```

A wheel is also attached to each [GitHub release](https://github.com/yashimosh/sorani-check/releases).

`setup` takes about 10-20 minutes for the full corpus, most of it building the index. To try it first in under a minute, use the 9 MB sample (about 6,000 pages; counts are much smaller):

```bash
sorani-check setup --sample
```

The database goes to `~/.local/share/sorani-check/sorani.db` (or `$XDG_DATA_HOME/sorani-check/`). Set `SORANI_CHECK_DB` or pass `--db` to put it elsewhere. If you already have the FineWeb-2 parquet file: `sorani-check build path/to/file.parquet`.

## Use it

| Command | What it does |
|---|---|
| `sorani-check usage "چاو"` | how a word or phrase is really used: count plus 15 real sentences with sources. Use it **before** writing. |
| `sorani-check check "چاوم لێتە."` | test a finished line: every word and every 2- and 3-word chunk, with counts. |
| `sorani-check attest "بەخێربێیت"` | count one exact phrase and show where it appears. |
| `sorani-check scan strings.txt` | test every Sorani line in a file (app strings, subtitles, captions); prints only the problems. `-` reads stdin. |
| `sorani-check info` | where the database is, how big, what it contains. |

Add `--json` to any command for machine-readable output. `check --strict` and `scan --strict` exit with code 1 when something is flagged, so you can use them in CI for translation files:

```bash
sorani-check scan --strict locales/ckb.txt
```

What the flags mean:

- **NOT FOUND**: no sentence in the corpus uses it. A word that is not found is almost always a typo, two words joined, a Persian or Arabic form, or English written in Kurdish letters. A chunk that is not found is usually a translated idiom.
- **rare**: a word used fewer than 20 times, or a chunk used fewer than 3 times. Worth a look, often fine.

## Use it from an AI assistant (MCP)

The MCP server lets Claude, Cursor, Cline or any MCP client check its own Sorani before it shows it to you.

Claude Code:

```bash
claude mcp add -s user sorani -- sorani-check mcp
```

Claude Desktop, Cursor, Cline (`claude_desktop_config.json`, `mcp.json`, ...):

```json
{
  "mcpServers": {
    "sorani": { "command": "sorani-check", "args": ["mcp"] }
  }
}
```

Tools:

| Tool | Use |
|---|---|
| `sorani_usage` | see how a word or phrase is used before writing it |
| `sorani_check` | check a finished line: words and 2/3-word chunks with counts and flags |
| `sorani_attest` | count one exact phrase, with examples |
| `sorani_scan` | check many lines at once; returns only the lines with problems |

A useful instruction for the assistant: *"Write Sorani from real use, not by translating. Look phrases up with sorani_usage first, then run sorani_check on every line and replace anything NOT FOUND."* A longer version is in [docs/WRITING-GUIDE.md](docs/WRITING-GUIDE.md).

## Use it from Python

```python
from sorani_check import Corpus

c = Corpus("/path/to/sorani.db")
c.attest("بەخێربێیت")["count"]          # 104
c.check("خۆشحاڵ بووم بە ناسینت").flagged  # chunks no page uses
```

## How it works

1. **Corpus.** [FineWeb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2), subset `ckb_Arab`: Sorani web pages (news, blogs, forums, shops) filtered by Hugging Face. About 555,000 pages.
2. **One spelling.** Text is folded to standard Sorani letters before indexing and before every lookup: Arabic ي ك ة to ی ک ە, the old "ه + zero-width non-joiner" for ە, Arabic-Indic and Persian digits, diacritics and tatweel removed. A phrase typed on an Arabic or Persian keyboard is still found.
3. **Sentences.** Pages are split into sentences; sentences with 3 to 60 words that are mostly Kurdish letters are kept, once per page (9 million sentences).
4. **Index.** SQLite with an FTS5 full-text index for exact phrase counts, plus a table of word counts. One lookup takes about 0.1 s.
5. **Chunks stay inside clauses.** `check` never counts a pair across a comma or full stop, so punctuation does not create false alarms.

## Limits

- **Counts say whether Kurds use a phrase, not whether it is right here.** A line can pass every count and still mean something else. Read the `usage` examples for the sense: «چاوم لێتە» passes, but it is mostly used in poems and love writing, not for "I'm keeping an eye on you".
- **It cannot judge tone or fit.** A native reader still has the last word on anything public.
- **Web text has its own bias.** It is mostly news and blogs. Everyday app phrases ("couldn't save", "try again") are rarer there than in speech, so for app screens treat a rare *pair* as advice, not an error. Some pages are themselves machine-translated: trust a phrase found on many different sites more than one found on a single site.
- **Longer lines are rarely found whole.** Short lines (2-4 words) should be; for longer ones, check the chunks.
- **Sorani only.** Kurmanji (`kmr_Latn` in FineWeb-2) is not built yet. Pull requests welcome.

## Data and licence

- Code: Apache-2.0 (see [LICENSE](LICENSE) and [NOTICE](NOTICE)).
- Corpus: not included. `setup` downloads FineWeb-2 from Hugging Face. FineWeb-2 is released under the [ODC-By v1.0](https://opendatacommons.org/licenses/by/1-0/) licence and is subject to Common Crawl's terms of use. If you publish counts or examples, cite FineWeb-2.
- Related: [kurdish-embedding-eval](https://github.com/yashimosh/kurdish-embedding-eval) (how embedding models handle Kurdish), [sorani-asr-bakeoff](https://github.com/yashimosh/sorani-asr-bakeoff) (Sorani speech-to-text).
