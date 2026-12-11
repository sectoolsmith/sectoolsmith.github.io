---
title: weak-crypto-scan: weak cryptography scanner for source code
description: Free scanner for MD5, SHA-1, DES, ECB, hardcoded keys, Math.random tokens and disabled TLS checks in git repos, plus a Claude skill that triages each hit.
h1: weak-crypto-scan: find weak cryptography in source code
crumb: weak-crypto-scan
---

Find weak, legacy and misused cryptography in one repository or in hundreds, and report only what holds up when someone reads the code.

{{demo-figure}}

[MD5 on passwords](/weak-crypto-scan/rules/hash-md5/). [Reset tokens made from the clock](/weak-crypto-scan/rules/date-token/). [`jwt.decode` where `jwt.verify` was meant](/weak-crypto-scan/rules/jwt-decode/). [Certificate checks switched off](/weak-crypto-scan/rules/tls-off/) "for now". A [key in the source](/weak-crypto-scan/rules/hard-key/) next to an [all-zero IV](/weak-crypto-scan/rules/static-iv/). Most codebases of a certain age have a few of these, and a plain text search for them buries the few that matter under hundreds that do not.

## How it works

The project does both halves of the job.

- **A scanner finds the leads.** One Python file with no dependencies runs {{rules}} rules over any branch of a repository in seconds, and over a hundred repositories in a minute or two. It reads git objects directly, so it checks nothing out and never touches a working copy. Values that look like secrets are masked before they are written. See [Use the scanner](/weak-crypto-scan/usage/).
- **A skill for Claude turns leads into findings.** Most hits are harmless: MD5 as a cache key, `Math.random()` picking a banner colour. The skill tells the agent how to read each hit in context, decide what the weak primitive protects, who can reach it and what an attacker gains, and then how to write up what is left. See [Use it with Claude](/weak-crypto-scan/claude-skill/).

The scanner runs on its own from a terminal, with no AI involved. The skill works in Claude Code, the Claude apps, the Agent SDK and other agents that load skills in the same format. The method the skill follows is also written for people: it is the [triage guide](/weak-crypto-scan/guide/).

## What it looks for

| Area | Examples | How to judge a hit |
|---|---|---|
| Hashing | MD5 and SHA-1 where they protect something: passwords, signatures, tokens | [Hashing](/weak-crypto-scan/guide/hashing/) |
| Password hashing | fast hashes on passwords, low work factors | [Password hashing](/weak-crypto-scan/guide/password-hashing/) |
| Ciphers | DES, 3DES, RC4, Blowfish, ECB mode, ciphers without an IV, constant IVs | [Ciphers](/weak-crypto-scan/guide/ciphers/) |
| Keys and secrets | hardcoded keys, environment variables with a literal fallback, private keys in tracked files | [Keys and secrets](/weak-crypto-scan/guide/keys-and-secrets/) |
| Randomness | `Math.random()`, Python `random`, `rand()`, UUID v1 or timestamps used as tokens, OTPs or codes | [Randomness](/weak-crypto-scan/guide/randomness/) |
| JWT | tokens read without verification, the `none` algorithm, no algorithm allow-list, expiry checks switched off | [JWT](/weak-crypto-scan/guide/jwt/) |
| Signatures | SHA-1 or MD5 based signature algorithms, signatures compared with `==` | [Signatures](/weak-crypto-scan/guide/signatures/) |
| Public-key crypto | RSA padding, RSA, DSA and DH keys under 2048 bits, elliptic curves under 224 bits | [Public-key crypto](/weak-crypto-scan/guide/public-key/) |
| Transport | TLS verification switched off, old protocol versions, SSH host-key checking switched off | [Transport](/weak-crypto-scan/guide/transport/) |
| Inventory | where hashing, encryption, signing, key exchange and JWT handling happen | [Cryptography inventory](/weak-crypto-scan/crypto-inventory/) |

Every rule has a page of its own with sample lines, the cases that are harmless and the fix: [all {{rules}} rules](/weak-crypto-scan/rules/).

## Languages

Language depth is uneven. The summary names C, C++, Rust and some other languages it has no rules for, but not every one, so a quiet result for code in another language does not mean the code is clean.

- Deepest for JavaScript and TypeScript.
- Solid for Python and PHP.
- One catch-all rule each for Java, Kotlin and C#, for Go, for Ruby, and for Swift and Objective-C.
- One rule each for `openssl` command lines and SQL crypto functions.
- Nothing for C, C++, Rust and others.

## From 41 raw hits to 8 findings

The demo in the picture holds planted weaknesses and nothing else, so every hit in it points at one. Ordinary code is not like that. The repository has a larger sample project, `shop-api`, also vulnerable on purpose, in which weaknesses sit next to harmless look-alikes. The scanner reports 41 raw hits in it. Asked for something "I can hand to the team, with what to fix first", Claude with an earlier version of the skill wrote a report with these findings:

| # | Severity | Finding | Where |
|---|---|---|---|
| 1 | Critical (conditional) | Back-office routes accept a token whose signature is never checked | `src/auth/token.js:25` |
| 2 | Critical | Payment webhook accepts calls with no signature | `src/payments/webhook.js:13` |
| 3 | Critical | Password-reset tokens can be computed | `src/auth/otp.js:10` |
| 4 | Critical (conditional) | Session-signing secret falls back to a value in the source | `src/config.js:3` |
| 5 | High | Login codes come from `Math.random()`, and nothing here limits guesses | `src/auth/otp.js:5` |
| 6 | High | Mail server certificate is not verified | `src/services/mailer.js:10` |
| 7 | High | Passwords are stored as unsalted MD5 | `src/auth/password.js:5` |
| 8 | High | Bank details are encrypted with a key in the source and a fixed IV | `src/utils/crypto.js:3` |

Each finding says what the code does, why it matters, how to fix it and how it was checked. The report also lists what was looked at and left out, with the reason: MD5 as a cache key, `Math.random()` for retry jitter, UUID v1 as an order number, a secret literal in a unit test. One MD5 signature is kept apart because the payment provider's API dictates it, and four questions go to the owners because the code alone cannot answer them.

The [whole report](/weak-crypto-scan/example-report/) can be read on this site. It is in the repository [exactly as it was written]({{blob}}/examples/shop-api-crypto-review.md) in one test run, next to [three more answers]({{blob}}/examples/README.md) and a list of what a reviewer found wrong with them. On real code the gap is usually wider than here: ten raw hits or more for every finding.

## Quick start

The scanner needs git and Python 3.9 or newer, and nothing else.

```bash
git clone https://github.com/sectoolsmith/weak-crypto-scan
python3 weak-crypto-scan/skills/weak-crypto-scan/scripts/scan_weak_crypto.py ~/work/services --out /tmp/weak-crypto-findings.tsv
```

`~/work/services` can be one repository or a folder that holds many. The summary goes to the terminal and the hits go to the file. The folder for the file has to exist already.

On Windows, type `python` or `py -3` in place of `python3`, and write the output to a folder that exists, for example `--out $env:TEMP\weak-crypto-findings.tsv` in PowerShell.

No code at hand? Scan the demo project from the picture. It gives 18 raw hits from 15 rules.

```bash
python3 weak-crypto-scan/skills/weak-crypto-scan/scripts/scan_weak_crypto.py weak-crypto-scan/demo/legacy-app --out /tmp/demo-hits.tsv
```

For the skill in Claude Code:

```text
/plugin marketplace add sectoolsmith/weak-crypto-scan
/plugin install weak-crypto-scan@weak-crypto-scan
```

Then ask in your own words, for example: "Go through this service and tell me where we use weak or outdated crypto. I need a report with what to fix first." The other ways to install are on the page [Install](/weak-crypto-scan/install/).

## What it is not

- It does not follow data. A regular expression cannot trace a key from a config file to a cipher call. Reading the code closes that gap, and only where someone reads.
- It reads one commit at a time, not git history.
- It is not a replacement for a SAST tool, a secret scanner or a dependency scanner. It is a fast first pass and a cryptography inventory that works anywhere git and Python do.

The full list is on the page [Limits and questions](/weak-crypto-scan/faq/), and [Compared with other tools](/weak-crypto-scan/compare/) says where Semgrep, CodeQL, Bandit or gitleaks is the better choice.

## Where to go next

- [Install](/weak-crypto-scan/install/) the scanner or the skill
- [Use the scanner](/weak-crypto-scan/usage/): options, the summary, the output file
- [Use it with Claude](/weak-crypto-scan/claude-skill/): what the skill does with the hits
- [Check pull requests](/weak-crypto-scan/ci/) for the hits they add
- [Rules](/weak-crypto-scan/rules/), the [triage guide](/weak-crypto-scan/guide/) and its table of [what to use instead](/weak-crypto-scan/guide/what-to-use-instead/)
- [Cryptography inventory](/weak-crypto-scan/crypto-inventory/) for crypto-agility and post-quantum planning
- [Migrate password hashes](/weak-crypto-scan/migrate-password-hashes/) from MD5 or SHA-1 without a mass reset
