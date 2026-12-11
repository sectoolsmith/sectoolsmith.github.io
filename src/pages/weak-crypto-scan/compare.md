---
title: weak-crypto-scan vs Semgrep, CodeQL, Bandit and gitleaks
description: Semgrep, CodeQL, Bandit and gitleaks compared with weak-crypto-scan for weak cryptography: what each reads, how it works, its licence and when to use which.
h1: weak-crypto-scan compared with Semgrep, CodeQL, Bandit and gitleaks
crumb: Compared with other tools
---

weak-crypto-scan is a regex pass over git, plus a method for reading the hits. Semgrep, CodeQL and Bandit understand the structure of code, gitleaks specialises in leaked secrets, and each of them is better at its own job. This page draws the lines, so that you can pick the right tool or combine them.

The facts about the other tools were read from each project's own documentation and repositories on 11 December 2026, and the sources are listed at the end. Tools change. If something here is wrong or out of date, please [open an issue]({{repo}}/issues).

## At a glance

| Tool | How it finds things | What it reads | Languages | Licence |
|---|---|---|---|---|
| weak-crypto-scan | regular expressions on lines, then a person or an agent reads each hit | any commit of many repositories, straight from git | any text, deepest for JavaScript and TypeScript | MIT |
| Semgrep Community Edition | patterns on the syntax tree, taint tracking inside one function | files on disk | more than 30 | LGPL 2.1 engine, rules under their own licence |
| CodeQL | queries over a database of the code, with data flow | a checked-out tree, some languages need a build | a fixed list, given below | MIT queries, the CLI is free for open source only |
| Bandit | checks on the Python syntax tree | files on disk | Python | Apache-2.0 |
| gitleaks | regular expressions and entropy, for secrets | lines added in git history, folders | any text | MIT |

## Semgrep

Semgrep matches patterns that look like code against the parsed syntax tree, so a rule can tell a call from a comment and a variable from a string. It needs no build. The Community Edition analyses one function or one file at a time. Analysis across files belongs to Semgrep Code, the proprietary product, which is free for up to 10 contributors and 10 private repositories, and paid above that.

Its public rule registry has cryptography rules for many languages: MD5 and SHA-1, DES and RC4, ECB mode, static IVs, hardcoded JWT and HMAC secrets, weak random number generators, the JWT `none` algorithm and decode without verify, switched-off TLS verification, and small keys. Coverage differs by language. A search of the public rules repository on 11 December 2026 found, for JavaScript, a rule for MD5 used on a password and no rule that reports every `createHash('md5')` or any `Math.random()` call. The paid rules were not checked.

Semgrep writes SARIF and other formats, accepts a hit with a `nosemgrep` comment, and reports only new findings with `--baseline-commit`.

The engine is LGPL 2.1. The rules that Semgrep maintains are under the Semgrep Rules License, which allows internal use and does not allow putting them into a competing product or service.

**Reach for Semgrep when** you want precise, syntax-aware matches in the code you have checked out, in CI or before a commit, with suppression comments and results that show only what a change added. It is also the tool for writing your own rule for an internal crypto wrapper, and it covers far more than cryptography.

**weak-crypto-scan fits better when** you want a quick cryptography inventory across many repositories, or across branches and tags, without checking anything out. It also applies one set of checks to every text file, including shell scripts, SQL and configuration, and comes with a written method for judging the hits.

## CodeQL

CodeQL builds a database from the code and runs queries over it. Its security queries follow data: they can tell whether a password reaches MD5, or whether a weak random number ends up in a token.

For cryptography, its standard queries cover weak ciphers, weak hashing of sensitive data, insecure randomness that flows into a security-sensitive value, missing JWT signature checks in JavaScript, Java and Go, switched-off certificate validation, and small keys. Two choices are deliberate and worth knowing:

- In most languages, the weak-hash queries report MD5 or SHA-1 only where sensitive data reaches the hash, so an MD5 cache key is not reported. Java is the exception: a medium-precision query in the security-extended suite reports any weak algorithm name that reaches a crypto API such as `MessageDigest.getInstance`.
- The hardcoded-credential queries for JavaScript, Python, Go, C# and Java are marked as low precision in their source, and the standard query suites leave them out. They can still be run by hand.

CodeQL supports C and C++, C#, Go, Java and Kotlin, JavaScript and TypeScript, Python, Ruby, Rust, Swift and GitHub Actions workflows. PHP is not on the list.

The query libraries are MIT-licensed. The command-line tool has its own terms: it is free for open-source codebases and for academic research, and analysing private code needs a paid GitHub licence.

CodeQL analyses a source tree that is checked out. Running one query across many repositories is possible on GitHub for repositories that already have CodeQL databases.

**Reach for CodeQL when** the question is whether a weak primitive really handles sensitive data. Because its queries trace data flow, they report far fewer harmless uses than a regex does. It fits teams whose code is on GitHub and who want results in pull requests with alert tracking.

**weak-crypto-scan fits better when** you need an inventory across many repositories or many refs, with no database and no build. It also fits code in languages that CodeQL does not support, such as PHP, private code without the paid licence, and the cases where you want to see every use, including the non-sensitive MD5 calls and hardcoded credentials that the default CodeQL suite leaves out by design.

## Bandit

Bandit is a security linter for Python, and only for Python. It parses each file into a syntax tree and runs checks on the nodes, so it understands call arguments and import aliases. Its MD5 and SHA-1 check, for example, leaves a call alone when it passes `usedforsecurity=False`.

For cryptography it has checks for MD5 and SHA-1, weak ciphers and ECB mode, the `random` module, hardcoded password strings, `verify=False` in HTTP calls, old TLS versions, small RSA, DSA and elliptic-curve keys, paramiko host-key policies, and imports of the unmaintained pycrypto package. Its list of checks has none for JWT handling and none for the parameters of bcrypt, PBKDF2 or scrypt.

Bandit writes SARIF, accepts a line with a `# nosec` comment, and can compare against a baseline. It is under the Apache-2.0 licence.

**Reach for Bandit when** the code is Python and you want a maintained, widely used linter in CI, in a pre-commit hook or in the editor. For the patterns it covers, it is more precise than a regex.

**weak-crypto-scan fits better when** the code is not only Python, when you want to sweep one branch of many repositories in a single run, or when the question includes JWT verification and password hashing settings. Expect more raw hits to read.

## gitleaks

gitleaks finds secrets: passwords, API keys, tokens and private keys. Its default configuration had 222 rules when this page was written, most of them for the token formats of specific providers. In git mode it reads the lines that each commit added, so it covers history.

It has no rules for weak algorithms. MD5, DES, ECB mode, switched-off TLS verification, insecure randomness and JWT verification mistakes are outside its purpose.

gitleaks writes SARIF and other formats, accepts a line with a `gitleaks:allow` comment, and supports a baseline. The tool is MIT-licensed. Its GitHub Action has a separate licence agreement. The project's README says that gitleaks is feature complete and will receive security patches only, and that its author is shifting his focus to a new scanner, Betterleaks.

**Reach for gitleaks, or another secret scanner, when** the question is whether credentials were ever committed, anywhere in history.

**weak-crypto-scan fits better when** the question is about algorithms and how cryptography is used. The two overlap only on hardcoded keys, and there a secret scanner is much broader. They complement each other: weak-crypto-scan reads one commit and says so, and points to a history scanner for the rest.

## What to pair it with

weak-crypto-scan is not a replacement for a SAST tool, a secret scanner or a dependency scanner. These cover what it leaves out:

| Gap | Tools | Licence |
|---|---|---|
| Secrets in git history | [gitleaks](https://github.com/gitleaks/gitleaks), or [TruffleHog](https://github.com/trufflesecurity/trufflehog), which can also check whether a secret is still live | MIT, AGPL-3.0 |
| Known vulnerabilities in dependencies | [OSV-Scanner](https://github.com/google/osv-scanner), or the audit command of your package manager | Apache-2.0 |
| TLS as a running server offers it | [testssl.sh](https://github.com/testssl/testssl.sh) or [SSLyze](https://github.com/nabla-c0d3/sslyze) | GPLv2, AGPL |
| A cryptography inventory in a standard format | the CBOM tools on the page [Cryptography inventory](/weak-crypto-scan/crypto-inventory/#it-is-not-a-cbom) | |

A common split: weak-crypto-scan for the wide sweep and the inventory, with the reading it needs, and Semgrep, CodeQL or Bandit as an enforced check in CI on the code that changes.

## Where weak-crypto-scan is the weaker tool

- **It does not understand code.** A regex matches a comment, a string and a test the same way as live code.
- **It does not follow data.** It cannot tell whether the value that reaches MD5 is a password or a cache key. Reading the code closes that gap, and only where someone reads.
- **It produces many hits by design.** Ten raw hits or more for every finding is usual. The [triage](/weak-crypto-scan/guide/) is the work.
- **It has no comment that accepts one line, and no SARIF output.** Paths and rules can be left out, and two scans can be [compared](/weak-crypto-scan/ci/).
- **Its language depth is uneven:** deepest for JavaScript and TypeScript, thin for Java, C#, Go and Ruby, and no rules of their own for C, C++ and Rust.
- **It is a young project.** The other tools on this page have years of use behind them.

More on this under [Limits and questions](/weak-crypto-scan/faq/).

## Sources

Semgrep:

- [Semgrep Community Edition compared with the paid products](https://docs.semgrep.dev/semgrep-pro-vs-oss) and [pricing](https://semgrep.dev/pricing/)
- [Licensing](https://docs.semgrep.dev/licensing) and the [Semgrep Rules License](https://semgrep.dev/legal/rules-license)
- [Command-line reference](https://docs.semgrep.dev/cli-reference) and [ignoring files and code](https://docs.semgrep.dev/ignoring-files-folders-code)
- [The public rules repository](https://github.com/semgrep/semgrep-rules)

CodeQL:

- [About code scanning with CodeQL](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-code-scanning)
- [Terms of the CodeQL command-line tool](https://github.com/github/codeql-cli-binaries/blob/main/LICENSE.md) and [about the CodeQL CLI](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-cli)
- Query help: [weak hashing of sensitive data](https://codeql.github.com/codeql-query-help/python/py-weak-sensitive-data-hashing/), [insecure randomness](https://codeql.github.com/codeql-query-help/javascript/js-insecure-randomness/), [missing JWT verification](https://codeql.github.com/codeql-query-help/javascript/js-jwt-missing-verification/), [a potentially weak algorithm in Java](https://codeql.github.com/codeql-query-help/java/java-potentially-weak-cryptographic-algorithm/)
- [Query suites](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-query-suites) and the [source of a hardcoded-credentials query](https://github.com/github/codeql/blob/main/javascript/ql/src/Security/CWE-798/HardcodedCredentials.ql)
- [Running queries across many repositories](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-vs-code/run-queries-at-scale)

Bandit:

- [The list of checks](https://bandit.readthedocs.io/en/latest/plugins/index.html) and the [call blacklist](https://bandit.readthedocs.io/en/latest/blacklists/blacklist_calls.html)
- [The hashlib check](https://bandit.readthedocs.io/en/latest/plugins/b324_hashlib.html) and [configuration](https://bandit.readthedocs.io/en/latest/config.html)
- [The repository](https://github.com/PyCQA/bandit)

gitleaks:

- [The repository and README](https://github.com/gitleaks/gitleaks) and the [default configuration](https://github.com/gitleaks/gitleaks/blob/master/config/gitleaks.toml)
- [gitleaks-action](https://github.com/gitleaks/gitleaks-action)
