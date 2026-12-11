---
title: sectoolsmith: small open-source security tools
description: sectoolsmith publishes small, free security tools that run anywhere and state their limits. The first is weak-crypto-scan, a scanner for weak cryptography.
kind: home
h1: Small security tools that state their limits
toc: no
---

sectoolsmith is a home for small, free security tools. Each one does a narrow job, runs with what a developer's machine already has, and says plainly what it does not cover.

There is one tool so far.

## weak-crypto-scan

[weak-crypto-scan](/weak-crypto-scan/) finds weak, legacy and misused cryptography in source code: MD5 and SHA-1 where they protect something, DES and ECB mode, hardcoded keys, tokens made with `Math.random()`, JWTs read without verification, and certificate checks that were switched off.

It has two halves:

- **A scanner.** One Python file with no dependencies runs {{rules}} rules over any branch, tag or commit of one git repository or of hundreds, without checking anything out.
- **A skill for Claude.** It tells an AI agent how to read each hit in context and report only what holds up.

Where to start:

- [What it does and what it finds](/weak-crypto-scan/)
- [Install it](/weak-crypto-scan/install/)
- [Run the scanner](/weak-crypto-scan/usage/)
- [An example report](/weak-crypto-scan/example-report/): a review of a sample project that is vulnerable on purpose
- [All {{rules}} rules](/weak-crypto-scan/rules/), each with a page of its own
- [The triage guide](/weak-crypto-scan/guide/): how to tell a finding from a harmless hit
- [Check pull requests](/weak-crypto-scan/ci/) for the weak-crypto hits they add
- [Cryptography inventory](/weak-crypto-scan/crypto-inventory/) for crypto-agility and post-quantum planning
- [Source code on GitHub]({{repo}})

## What to expect from a tool published here

- **It runs anywhere.** weak-crypto-scan needs git and Python 3.9 or newer, and nothing else: no build, no account and no service.
- **The scanner keeps your code on your machine.** It makes no network calls of its own. The git commands it runs contact the remotes of your clone in two cases: when you ask for a fetch, and when a partial clone does not yet hold what the scan reads. An AI agent that uses the skill is different: what it reads goes to its model provider.
- **The limits are written down.** For this tool they are on the pages [Limits and questions](/weak-crypto-scan/faq/) and [Compared with other tools](/weak-crypto-scan/compare/).
- **It is free.** The code is under the MIT licence.

## Who maintains it

sectoolsmith is maintained by Sandeep Gupta ([@sk-gupta](https://github.com/sk-gupta)). Bug reports and ideas are welcome as [issues]({{repo}}/issues) on the repository of the tool they concern.
