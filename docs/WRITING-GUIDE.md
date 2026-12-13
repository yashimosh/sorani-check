# Writing Sorani that reads as Kurdish

A short method for anyone (or any AI model) producing Sorani text: app strings, captions, subtitles, lessons, messages. It pairs with `sorani-check`.

## Why text goes wrong
Most bad Sorani is written in English first, in the writer's head or in a model's, and then translated. It comes out as English ideas in Kurdish words: phrases no Kurd says, bookish or Persian/Arabic words where people use plain Kurdish ones, and spelling from the wrong keyboard. Every word can be spelled correctly and the line still reads as foreign.

## The method
1. **Start in Kurdish, not from an English sentence.** Ask what a Kurd says in this moment (welcoming someone, thanking a friend, a sale) and look it up first: `sorani-check usage "..."`. Take the wording from real use.
2. **Check every finished line:** `sorani-check check "..."`. Every word should appear at least about 20 times; a word that appears 0 times is almost always a typo, a joined word, a Persian form or English in Kurdish letters. For captions and short sayings, every 2-word chunk should appear too. Replace anything NOT FOUND with a phrase that is found, or write down why it stays.
3. **Prefer the everyday word.** When the corpus shows both a Kurdish word and a borrowed Arabic or Persian one for the same meaning, use whichever Kurds use more.
4. **Standard spelling:** ە ێ ۆ ڵ ڕ ی ک. Never Arabic ي or ك, never ه plus a hidden joiner for ە. (`sorani-check` folds these when searching, so it will not complain; what you publish must already be right.)
5. **Tone fits the place:** social posts are how people talk (warm, short); app screens plain standard; lessons standard written Sorani.
6. **Show the evidence** in review: next to each line, its counts and one real example link, so a reviewer can see it is real use.
7. **A native reader has the last word** on public text. The check removes the obvious faults; it cannot judge tone or fit.

## For app strings
Interface phrases ("couldn't save", "try again") are rare on news and blog pages, which make up most of the corpus. For app screens, treat a rare or missing 2-word pair as advice; a missing *word* is still almost always a real error. Run the whole file at once:

```bash
sorani-check scan locales/ckb.txt
```

## Prompt for an AI assistant with the MCP server

> You are writing Sorani (Central Kurdish). Do not translate from English in your head. Before writing a phrase, look it up with `sorani_usage` and take the wording from the real examples, reading them for the sense. After writing, run `sorani_check` on every line. Replace any word or chunk marked "not found" with phrasing that is found, then check again. Use standard Sorani letters (ە ێ ۆ ڵ ڕ ی ک). Say clearly that a native speaker should read the final text.
