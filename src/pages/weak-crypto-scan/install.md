---
title: Install weak-crypto-scan: one Python file or a Claude skill
h1: Install weak-crypto-scan
crumb: Install
description: Install the weak-crypto-scan scanner or its Claude skill: one Python file with no dependencies, a Claude Code plugin, a skill folder or an upload.
---

The scanner is one Python file, so installing it means getting that file. The skill for Claude is the same file plus the instructions an agent needs, and it installs as a plugin, as a folder or as an upload.

## Requirements

- git
- Python 3.9 or newer

There are no other dependencies and no account to create, and the scanner runs on Linux, macOS and Windows. It needs network access only when you pass `--fetch` or scan a partial clone: see [Which commit is scanned](/weak-crypto-scan/usage/#which-commit-is-scanned).

## The scanner on its own

Clone the repository at the release:

```bash
git clone --branch {{tag}} https://github.com/sectoolsmith/weak-crypto-scan
python3 weak-crypto-scan/skills/weak-crypto-scan/scripts/scan_weak_crypto.py --version
```

Or fetch the one file, here from release {{version}}:

```bash
curl -fsSLo scan_weak_crypto.py {{raw}}/skills/weak-crypto-scan/scripts/scan_weak_crypto.py
python3 scan_weak_crypto.py --version
```

Both print `{{version}}`. In Windows PowerShell, type `curl.exe` in place of `curl`. A tag can be moved by whoever controls the repository. To be sure that the file never changes under you, put a commit hash in the address in place of `{{tag}}`.

To check that every rule works with the git and Python on your machine, run the self-test:

```bash
python3 weak-crypto-scan/skills/weak-crypto-scan/scripts/scan_weak_crypto.py --self-test
```

If you fetched the file on its own, run `python3 scan_weak_crypto.py --self-test` in its folder.

It runs every rule against built-in sample lines with both regex engines and ends with this line:

```text
self-test passed: {{rules}} rules, {{samples}} sample lines
```

On Windows the interpreter is usually called `python` or `py -3`.

Next: [Use the scanner](/weak-crypto-scan/usage/).

## Claude Code, as a plugin

In Claude Code, run these two commands:

```text
/plugin marketplace add sectoolsmith/weak-crypto-scan
/plugin install weak-crypto-scan@weak-crypto-scan
```

The first adds the repository as a source of plugins and the second installs the plugin from it. After that, ask in your own words. The skill is picked up for requests such as "are we still using MD5 or SHA-1 anywhere in this service?".

## Claude Code or another agent, as a skill folder

A skill is a folder with a `SKILL.md` file in it. Copy the folder to where your agent looks for skills. For Claude Code that is `~/.claude/skills/`:

```bash
git clone --branch {{tag}} https://github.com/sectoolsmith/weak-crypto-scan
mkdir -p ~/.claude/skills
cp -R weak-crypto-scan/skills/weak-crypto-scan ~/.claude/skills/
```

The `mkdir` matters on a machine that has no skills folder yet: without it, `cp` would put the contents of the skill straight into `~/.claude/skills/`. Use `.claude/skills/` inside a project instead, to share the skill with everyone who works on that project.

With the `skills` command-line tool the same thing is:

```bash
npx skills add sectoolsmith/weak-crypto-scan --skill weak-crypto-scan
```

## Claude apps

Download `weak-crypto-scan.skill` from the [latest release]({{repo}}/releases/latest), or zip the folder `skills/weak-crypto-scan` yourself, and upload it in the Skills section of the app's settings.

The skill has to run where the code is, so it is most useful in a session that can reach your repositories.

## Updating

Releases are listed in the [changelog](/weak-crypto-scan/changelog/). A clone made at a release moves to a newer one with `git fetch --tags` and then `git checkout` with the new tag. A copied skill folder or a fetched file is replaced by copying or fetching it again. `--version` tells you which release a file is.

## Next steps

- [Use the scanner](/weak-crypto-scan/usage/)
- [Use it with Claude](/weak-crypto-scan/claude-skill/)
- [Check pull requests](/weak-crypto-scan/ci/)
