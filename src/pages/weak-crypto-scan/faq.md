---
title: weak-crypto-scan limits and FAQ: history, languages, CI
h1: weak-crypto-scan: limits and questions
crumb: Limits and questions
description: What weak-crypto-scan cannot see, and short answers to common questions: false positives, languages, git history, privacy, Windows and CI.
---

A tool that looks for weak cryptography should be clear about its own weak spots. This page lists what the scanner cannot see, then answers the questions that come up most.

## Limits

- **No data flow.** A regex cannot follow a key from a config file to a cipher call, or tell whether the value that reaches MD5 is a password. Reading the code closes that gap, and only where someone reads.
- **One commit at a time.** Not git history, and not other branches unless you scan them.
- **Text files in the repository.** Not binaries, not deployed configuration, and not the paths left out by default: third-party code, lock files, minified and generated files, documentation and markup. The list is under [Pick rules and paths](/weak-crypto-scan/usage/#pick-rules-and-paths).
- **Code that arrives as a dependency.** A library that your own team maintains is skipped together with third-party packages, unless you [scan it at the commit the service pins](/weak-crypto-scan/usage/#a-library-of-your-own-that-the-service-depends-on).
- **Uneven language depth.** Deepest for JavaScript and TypeScript, solid for Python and PHP, one catch-all rule each for Java, Kotlin and C#, for Go, for Ruby, and for Swift and Objective-C, a rule each for `openssl` command lines and SQL crypto functions, and nothing for C, C++, Rust and others. The summary names some of the languages it has no rules for, such as C, C++ and Rust, but not all of them, so a quiet result does not mean clean code.
- **No comment that accepts one line.** Leave paths out with `--exclude` and rules with `--skip-rules`.
- **Masking is best effort.** A secret that does not look like one is written as it is. Treat the output file as sensitive.
- **Not a replacement** for a SAST tool, a secret scanner or a dependency scanner. It is a fast first pass and a cryptography inventory that works anywhere git and Python do. [Compared with other tools](/weak-crypto-scan/compare/) says which tool covers what.

## Questions

### Do I need Claude to use it?

No. The scanner is an ordinary command-line tool, and the [triage guide](/weak-crypto-scan/guide/) is written so that a person can follow it too.

### Why are there so many hits?

Because a hit is a lead, not a finding. The scanner reports every place where a weak primitive appears, and most of those places protect nothing: MD5 as a cache key, `Math.random()` for a retry delay, a secret literal in a unit test. Ten raw hits or more for every finding is usual on real code.

Start with the hits of the kind `weak`, and read the page of each rule that fired. It lists when a hit is a finding and when it is harmless: [Rules](/weak-crypto-scan/rules/).

### How do I accept a hit that is harmless?

There is no inline marker yet. Leave a path out with `--exclude '**/fixtures/**'`, or a rule with `--skip-rules`. In a pull-request check, [compare two scans](/weak-crypto-scan/ci/), so that only new hits are shown.

### Does my code leave my machine?

Not through the scanner. It makes no network calls of its own. The git commands it runs contact the remotes of your clone in two cases: `git fetch` when you pass `--fetch` (which can reach a submodule's remote too), and, in a partial clone (one made with `--filter=blob:none`, for example), the download of the objects the clone does not hold yet, mostly file contents. An AI agent is different: what it reads goes to its model provider, as with any other task you give it. That is why the scanner masks secret-looking values in its output, and why [`--mask`](/weak-crypto-scan/usage/#secrets-in-the-output) exists for reading a flagged file without the values in it.

### Does it scan git history?

No. It reads one commit of each repository. A secret that was committed and later deleted is still in history, and a history scanner such as gitleaks or TruffleHog finds it. You can scan any older commit, tag or branch with `--ref`.

### Which commit does it scan?

By default the remote's default branch, as your clone last fetched it, and not what is checked out. The summary names the ref, the commit and its date for every repository. See [Which commit is scanned](/weak-crypto-scan/usage/#which-commit-is-scanned).

### Why regular expressions and not a parser?

A regex pass needs no build, no language toolchain and no checkout, so it runs on any commit of any repository within seconds. The price is that it cannot follow data and that it matches harmless code. The other half of the project, the triage method, exists to pay that price.

### Can it fail my build?

Not by itself: the exit code is 0 whether or not there are hits. It is not 0 only when a target failed, nothing could be scanned or the command line was wrong. The page [Check pull requests](/weak-crypto-scan/ci/) shows a job that warns about the hits a pull request adds, and how to make it block for chosen rules.

### Does it write SARIF or JSON?

No. The output is a tab-separated file with six columns, which `cut`, `awk`, `sort` and a spreadsheet all read.

### Does it run on Windows?

Yes. The tests run on Linux, macOS and Windows for every change. On Windows the interpreter is usually called `python` or `py -3`, and `--out` has to name a folder that exists, for example `$env:TEMP` in PowerShell.

### Does it say whether an organisation is ready for post-quantum cryptography?

No. It gives you the list that such work starts from: where RSA, Diffie-Hellman, signatures and JWT algorithms appear in the code, with the uneven language depth described above. Certificates, TLS termination and key stores live outside the code and are not covered. See [Cryptography inventory](/weak-crypto-scan/crypto-inventory/).

### How long does a scan take?

Seconds for a repository, and a minute or two for a hundred. A full review by Claude took 12 to 27 minutes in the four test runs behind the project's examples, and those projects are very small.

### How is it tested?

Every rule has sample lines it must match, and most also have lines it must leave alone: {{samples}} in all. `--self-test` runs them with both regex engines, and a second test drives the command line end to end. Both run on three operating systems for every change.

The sample projects in the repository, under `demo/` and `evals/`, are vulnerable on purpose. Every key, password and token in them is made up, and so are the companies they name.

### I found a miss, a noisy rule or a wrong verdict. What now?

All three are bugs. Please [open an issue]({{repo}}/issues) with a short, made-up code example. The repository's [contributing guide]({{blob}}/CONTRIBUTING.md) says how to add a rule and what a pull request needs. For a security problem in the scanner itself, follow the [security policy]({{blob}}/SECURITY.md).

Never paste a real secret into an issue. A made-up value of the same shape is enough.

### Which licence?

MIT. The [licence text]({{blob}}/LICENSE) is in the repository.
