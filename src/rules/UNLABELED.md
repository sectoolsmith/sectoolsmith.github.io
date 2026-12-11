---
title: What an UNLABELED row means in weak-crypto-scan output
description: Why a scan row can carry no rule name: git grep and Python's regex engine disagree on a line. What that means, and how to read and judge the line by hand.
languages: Any
related: CRYPTO_FN, HASH_NAME, CIPHER_ALGO, KEY_ASSIGN
---

`UNLABELED` is not a rule of the pack. The scanner adds it itself. A scan works in two steps: by default `git grep -P` finds the lines that match any rule, and then the scanner names the rules that match each of those lines with Python's own regular-expression engine. When the first step matched a line and the second step names no rule for it, the row is labelled `UNLABELED`. The two engines do not treat every pattern exactly alike, and this marker is where such a difference shows. It is rare. Treat it as `review`.

## What a hit tells you

- **Something in the line looked like one of the rules to git's engine.** The line is a lead like any other, only without a name.
- **Not which rule, and not why.** The row holds the file, the line number and the text, with secret-looking values masked as in every other row. Nothing more is known about it.
- **Nothing about the code's quality.** The marker comes from how the scanner works, not from anything wrong in the line.

## What to check

1. **Read the line by hand.** Compare it with the rule list (`--list-rules`) and decide which rule it resembles: a hash name, a cipher, a key, a random call.
2. **Then judge it as that rule's page says.** The verdict follows the rule it resembles, not the marker.
3. **Read the file around it with `--mask`** if the line sits near keys or passwords, so that their values are masked while you read.
4. **Run the scan again with `--engine python`** if you want a second view. With that option the scanner uses Python's engine for both steps, so the two runs can be compared line by line with `--diff`.

If a made-up line of the same shape reproduces it, it is worth an issue on the project, as a rule that misses or matches in the wrong place is a bug there. Never paste a real secret into an issue.
