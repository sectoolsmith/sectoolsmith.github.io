---
title: Minified bundles in weak-crypto-scan: the LONGLINE row
description: A match on a line over 1500 bytes is shown only as its length and rule names. Why, how to tell a minified bundle, and how to exclude it or read the match.
languages: Any
related: PRIVKEY, HASH_MD5, MATH_RANDOM, CRYPTO_FN
---

`LONGLINE` is not a rule of the pack. The scanner adds it itself when a rule matches on a line longer than 1500 bytes, which is usually minified or generated code. Text in a non-Latin script takes two or three bytes a character, so a shorter line of such text can be listed too. It does not print such a line. The row gives the line's length and the names of the rules that matched, for example `[line of 3243 chars] matched: HASH_MD5, HASH_OTHER`, where the length is in bytes. Treat it as `review`: the hit says where to look, not what was found.

## What a hit tells you

- **The file is probably not hand-written.** A line that long is nearly always a minified bundle, generated code or embedded data, unless it holds text in a non-Latin script.
- **Which rules fired.** The rule names in the row are the leads inside that line. They are reported in this one row, not as rows of their own.
- **On a very long line, nothing more.** Above a much larger size the rules are not named at all, and the row reads `matched: not checked`.

A private key header on a long line is the exception: it is reported as `PRIVKEY`, with the key material not shown.

## What to check

1. **Find out what the file is.** Look at its path, its first characters and whether a build step writes it.
2. **If it is third-party or generated, exclude it and run the scan again.** The default exclusions already leave out `*.min.js`, `*.bundle.js`, `dist/` and source maps, so a `LONGLINE` hit is usually a file in a place the defaults do not know, such as a build folder under another name.
3. **If it is the team's own code in one long line, open it and search around the named rules.** Print a short window around the match instead of the whole line:

```bash
grep -o ".\{0,80\}createHash('md5').\{0,80\}" public/app.js
python3 scan_weak_crypto.py ~/work/app --exclude '**/public/build/**' --out hits.tsv
```

`--list-excludes` shows what is left out by default.

## What the rule cannot see

- `--skip-rules LONGLINE` is refused, because it is not a rule of the pack. Leave the file out with `--exclude` instead.
- `--rules` still applies: with `--rules RAND_CALL`, a long line that only matches `HASH_MD5` gives no `LONGLINE` row.
- The text of the line is not in the output, so any finding in it has to be read in the file itself.
