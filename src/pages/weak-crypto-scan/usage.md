---
title: Run weak-crypto-scan: options, output file and exit codes
crumb: Use the scanner
description: Run the weak-crypto-scan scanner on one git repository or many: which commit it reads, the summary, the output file, every option and the exit codes.
---

The scanner is one Python file. It reads code straight from git, prints a summary on the terminal and writes the raw hits to a tab-separated file. It needs git and Python 3.9 or newer.

## Run a scan

```bash
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py ~/work/services --out /tmp/weak-crypto-findings.tsv
```

The path can be any of these, and several paths can be given in one run:

- a git repository, normal or bare
- a folder that holds many repositories (they are found up to four levels down)
- a folder inside a repository
- a plain folder that is not under git

Pass the folder that holds the repositories, not each repository in turn: one run gives one summary. Repositories deeper than four levels are not found, and the summary does not name them. A plain folder that sits next to the repositories is skipped, not scanned: pass it as a path of its own.

Write `--out` somewhere outside the repositories you scan, so that the result cannot end up in a commit. The folder has to exist: the scanner does not create it, and stops with a Python error, and no summary, if it is missing.

## Which commit is scanned

By default each repository is scanned at its remote's default branch, as the clone last fetched it. That is the code that ships, and local checkouts are often on another branch, stale or half edited. Nothing is checked out and the working copy is not touched.

| You want | Option |
|---|---|
| the remote's default branch as last fetched | nothing: this is the default, `--ref auto` |
| another branch, a tag or a commit | `--ref origin/staging`, `--ref v2.3.0`, `--ref 04badcf` |
| what is checked out | `--ref HEAD` |
| the files on disk, uncommitted work included | `--worktree` |
| the newest state of the remote | add `--fetch` |

`--fetch` runs `git fetch --no-tags origin` in each repository first. With the fetch settings of an ordinary clone it updates remote-tracking branches only, not tags, and leaves working copies and local branches alone, but it needs network access and credentials. A clone whose own fetch settings write to refs other than remote-tracking branches is different: in a mirror clone (`git clone --mirror`) the fetch updates every ref, local branches and tags included. A bare clone made with `git clone --bare` has no fetch settings: the fetch moves none of its branches or tags, and the scan stays at the commit the clone already had, with no note. To scan a bare repository with `--fetch`, keep it as a mirror clone. With git's default settings the fetch also reaches into a submodule whose repository the clone already holds, from the submodule's own remote, when the fetched commits point that submodule at a commit it does not have yet. To scan a tag that is newer than your clone, run `git fetch --tags` in that repository first. Without `--fetch` the scan stays offline, with one exception: in a partial clone (one made with `--filter=blob:none`, for example), git downloads from the remote the objects the clone does not hold yet, mostly file contents. If the remote cannot be reached when the scan needs such an object, the repository is reported as `FAILED`.

A plain folder has no branch and no commit, so it is scanned as it is on disk.

## Read the summary first

The summary tells you whether the scan covered what you think it covered. Check it before the hits, because a quiet repository and an unscanned repository look the same in the hit list.

```text
weak-crypto scan {{version}}   engine=git   rules={{rules}}   redaction=on
targets: 3 scanned, 0 skipped, 0 failed   raw hits: 18   output: /tmp/weak-crypto-findings.tsv

repo           ref          commit     date         hits  note
billing-api    origin/main  04badcf    2025-03-01     11
gateway        origin/main  54fc68d    2025-03-01      7
notifications  origin/main  f4ec3e8    2025-03-01      0  almost no files at this ref: is the code on another branch, or not committed (--worktree)?

rule               kind         hits  repos
CSPRNG_GOOD        good            1      1
TLS_OFF            weak            2      2
SECRET_DEFAULT     weak            1      1
HARD_KEY           weak            1      1
TIMING_GOOD        good            2      2
SIG_COMPARE        review          2      1
CRYPTO_FN          inventory       1      1
PY_HASH            weak            2      1
PY_RANDOM          review          2      1
GO_CRYPTO          review          4      1
no hits from 46 rule(s): HASH_MD5, HASH_SHA1, HMAC_WEAK, HASH_OTHER, MD5_LIB, MD5_CALL, HASH_NAME, CRYPTOJS_WEAK,
  ...

Note: 1 repo(s) were scanned at the ref shown above, which is not the commit checked out there.
      Use --ref HEAD for the checkout, or --worktree for the files on disk including uncommitted work.
Raw hits are leads, not findings. Read each one in context before reporting it.
```

Three things to look at:

- **Targets.** Fix or note every failed or skipped target. A repository that dropped out is not a clean repository.
- **The table of repositories.** It names the ref, the commit and the commit date that were read, and a note when something is off.
- **The table of rules.** Only rules with hits get a row. The others are named on the `no hits from` line, which is worth keeping when the scan is used as an inventory.

The notes and what to do about them:

| Note | What it means |
|---|---|
| `almost no files at this ref` | The code is not at the commit that was scanned. Often the default branch is empty and the code lives on another one. Find it with `git branch -r --sort=-committerdate` and scan again with `--ref`, or with `--worktree` if the files were never committed. The repository is not covered until then. |
| `not a git repository: these are the files on disk` | The target is a plain folder. There is no commit to cite, and nothing says whether this is the code that ships. |
| `SKIPPED: not a git repository: pass this folder by itself to scan its files` | A folder next to the repositories that is not one. Nothing in it was scanned. Pass it as a path of its own if it holds code. |
| `last fetch N days ago`, `cloned N days ago and never fetched` | The result describes the code as it was then. Scan again with `--fetch`. |
| `fetch failed, scanned what was already here` | `--fetch` did not complete, so the result may describe older code: compare the commit in the summary with the remote's. The note also appears when only a submodule's remote failed, and the repository itself is then up to date. |
| `no rules for: Rust (12 files)` | That part of the repository was not covered. |
| `default branch of the remote not known here, scanned the checkout` | The clone does not record which branch the remote treats as default. Name the branch with `--ref`. |
| `N submodule(s) not scanned` | A submodule is a repository of its own. Scan its folder as well if the code is yours. |
| `N repo(s) nested below this folder not scanned` | The path is part of a larger repository and has other repositories inside it. Pass those as paths of their own. |
| `git grep gave up on a very long line` | Handled for you by the slower built-in engine. Nothing to do. |

## The output file

The file is tab-separated, with a header row and then one row for each hit, in these columns:

| Column | Content |
|---|---|
| `repo` | the repository, by folder name |
| `rule` | the [rule](/weak-crypto-scan/rules/) that matched |
| `kind` | `weak`, `review`, `inventory` or `good` |
| `path` | the file, relative to the repository |
| `line` | the line number |
| `text` | the matching line, with secret-looking values masked |

One line of code can match several rules, and then it has one row for each.

Count before you read:

```bash
tail -n +2 /tmp/weak-crypto-findings.tsv | cut -f2,3 | sort | uniq -c | sort -rn
```

A hit is a lead, not a finding. Most are harmless once someone has read the code around them, and the [triage guide](/weak-crypto-scan/guide/) says how to decide. The kind sets the order of work:

| Kind | Meaning | What to do |
|---|---|---|
| `weak` | usually a real problem, or needs a stated reason | read every hit |
| `review` | depends on what the value is used for | filter, then read what could matter |
| `inventory` | neutral: shows where crypto happens | use it to find the code worth reading end to end |
| `good` | the safe primitive is already in use | context: the team knows the right tool |

## Options

| Option | What it does |
|---|---|
| `--out FILE` | where the hits go, in a folder that exists. `-` is standard output. The default is `weak-crypto-findings.tsv` in the current folder |
| `--ref REF` | scan a branch, tag or commit in every repository. `--ref HEAD` is what is checked out |
| `--worktree` | scan the files on disk, tracked and untracked, minus what git ignores |
| `--fetch` | run `git fetch --no-tags origin` in each repository first. Tags are not fetched, unless the clone's own fetch settings name them, as in a mirror clone |
| `--only 'api-*'`, `--skip '*-docs'` | pick repositories by name inside a folder of repositories |
| `--rules 'JWT_*,TLS_OFF'`, `--skip-rules '*_GOOD'` | pick rules by name |
| `--exclude '**/fixtures/**'` | leave more paths out, in git's glob syntax. Can be repeated |
| `--no-default-excludes` | also scan the paths that are left out by default |
| `--no-redact` | write matching lines as they are, secrets included |
| `--engine git`, `--engine python` | which regex engine runs the rules. The default picks git when it supports `-P` |
| `--jobs 8`, `--timeout 900` | repositories scanned in parallel (default 4), and the time limit for each in seconds (default 600) |
| `--diff OLD.tsv NEW.tsv` | no scan: compare two output files |
| `--mask FILE` | no scan: print a file with secret-looking values masked |
| `--list-rules`, `--list-excludes` | print the rule pack, or the paths left out by default |
| `--self-test`, `--version` | check every rule on this machine, or print the version |

`--only`, `--skip`, `--rules` and `--skip-rules` take shell-style patterns, several separated by commas, and can be repeated.

## Pick rules and paths

To look at one subject, run only its rules:

```bash
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py ~/work/services --rules 'JWT_*,TLS_OFF' --out /tmp/jwt-tls.tsv
```

`--list-rules` prints every rule with its kind and meaning. The same list, with a page for each rule, is under [Rules](/weak-crypto-scan/rules/).

Some paths are left out by default, because hits in them are almost never yours to fix: third-party code, lock files, minified and generated files, documentation and markup. These are the {{excludes}} patterns:

{{exclude-list}}

`--exclude` adds to this list and `--no-default-excludes` drops it. Inside a git repository, files that git ignores are never scanned, whatever options you pass. That is the usual state of an installed `node_modules` folder.

There is no comment that accepts one line. To drop a group of harmless hits, leave the path out with `--exclude` or the rule out with `--skip-rules`.

## Compare two scans

`--diff` prints the hits that are in one output file and not in the other: `-` rows are only in the first file, `+` rows only in the second.

```bash
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py ~/work/shop-api --ref origin/main --out /tmp/main.tsv
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py ~/work/shop-api --ref origin/release --out /tmp/release.tsv
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py --diff /tmp/main.tsv /tmp/release.tsv
```

A line on standard error counts both sides. Each row on standard output starts with `-` or `+`, followed by the six columns of the output file. The same code on a different line of the same file counts as the same hit, so moving a function within a file does not show up as a change. Moving it to another file does, and so does renaming the file. When the second scan has more copies of the same line in the same file than the first, there is one `+` row, with the line number of the first copy.

Two uses: a branch that holds fixes that have not shipped yet, and a pull request, which can be [checked for the hits it adds](/weak-crypto-scan/ci/).

## A library of your own that the service depends on

The code that hashes a service's passwords and signs its tokens often sits in a library that the same team maintains, and that the service pulls in as a dependency. A scan of the service does not read it, because dependency folders are left out. A scan of a folder that holds both repositories reads the library at its default branch, which is often not the commit the service runs. That commit is in the service's lock file, so scan the library there:

```bash
grep 'resolved.*platform-auth' ~/work/bookings-api/package-lock.json
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py --ref a2a2bff ~/work/platform-auth --out /tmp/platform-auth-hits.tsv
```

The `grep` shows the line that pins the library, which ends in the commit, here one that starts with `a2a2bff`. A tag works for `--ref` too.

- Give the library a run of its own. `--ref` applies to every path on the command line, and a repository that does not have that commit is skipped.
- When services pin different commits, scan each one. `--diff` compares two of the scans.
- If nothing pins the library, or your build does not use the lock file, scan the branch the build pulls from.
- Without a clone of the library, copy the installed package (for example `node_modules/@scope/name`) to a scratch folder and scan the copy, because inside a git repository the scanner leaves out whatever git ignores.

## Secrets in the output

A scan for hardcoded keys finds lines that contain keys. The scanner masks values that look like secrets (`<redacted:N>`, where N is the length) before it writes them, so that they do not end up in a results file or in an AI agent's context. Masking is pattern-based and best effort:

- Treat the output file as sensitive anyway, and write it outside your repositories.
- A secret that was committed stays in git history after the line is deleted. Rotate it, then remove it.
- This scanner reads one commit, not history. A history scanner such as gitleaks or TruffleHog covers that.

The same problem comes back when someone, or an agent, opens a flagged file to read the code around a hit: the file holds the key. `--mask` is for that. It prints the file with line numbers, with its secret-looking values masked and everything else as it is:

```bash
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py --mask src/config.js
git show origin/main:src/config.js | python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py --mask
```

```text
9 line(s), 2 masked. Masking is best effort: a secret that does not look like one is still shown.
     1  'use strict';
     2
     3  // If the variable is not set, the service starts anyway, with a key that anyone can read here.
     4  const VAULT_KEY = process.env.VAULT_KEY || '<redacted:17>';
     5
     6  // A signing secret in the source code: everyone who can read the repository has it.
     7  const SESSION_SECRET = '<redacted:22>';
     8
     9  module.exports = { VAULT_KEY, SESSION_SECRET };
```

`--mask` hides more than the scan output does, and it still has gaps: a value that does not look random is shown as it is when its line names nothing secret (`const DEFAULT = "letmein-please"`), or when it is a bare `value:` line that does not follow a secret-looking `name:` line.

`--no-redact` switches masking off for a scan. Use it only when you must see a value to judge a hit, and keep that output file private.

If you find a secret shape that the masking misses, please [open an issue]({{repo}}/issues) with a made-up value of the same shape. Never paste a real one.

## Check the scanner itself

```bash
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py --self-test
```

The self-test runs every rule against built-in sample lines, {{samples}} in this release, with each of the two regex engines. The engines are `git grep -P`, which is fast, and Python's `re` module, which is slower. They give the same rows, so there is no reason to run both. If results look odd on a machine, the self-test is the first thing to run.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | the scan completed, with or without hits |
| 1 | a target failed, nothing could be scanned, or an option was wrong, such as a rule pattern that matches no rule |
| 2 | the command line could not be read, such as an unknown option |

Hits do not change the exit code. To act on hits in a build, compare two scans as on the page [Check pull requests](/weak-crypto-scan/ci/).
