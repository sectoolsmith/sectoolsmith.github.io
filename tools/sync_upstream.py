#!/usr/bin/env python3
"""Copy what the site needs from a weak-crypto-scan checkout, at one tag.

Everything is read with `git show`, so the checkout's working tree and its
current branch are left alone, and nothing is written into it.

Writes src/upstream/weak-crypto-scan/:
  rules.json     the rule pack, the self-test's sample lines and the two
                 markers the scanner adds itself
  triage.md      the triage guide (the source of the guide chapters)
  CHANGELOG.md   the changelog
  demo.svg       the picture of the scanner's output
  example-report.md, examples-README.md
                 one example report and the notes on how the examples were checked
  LICENSE        the tool's licence, which covers the files copied from it
  source.json    which tag and commit all of the above came from

  python3 tools/sync_upstream.py --repo ../weak-crypto-scan --ref v1.0.1

Needs Python 3.9+ and git. No other dependencies.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEST = os.path.join(ROOT, "src", "upstream", "weak-crypto-scan")
REPOSITORY = "https://github.com/sectoolsmith/weak-crypto-scan"

SCANNER = "skills/weak-crypto-scan/scripts/scan_weak_crypto.py"
COPIES = {
    "skills/weak-crypto-scan/references/triage.md": "triage.md",
    "CHANGELOG.md": "CHANGELOG.md",
    "assets/demo.svg": "demo.svg",
    "examples/shop-api-crypto-review.md": "example-report.md",
    "examples/README.md": "examples-README.md",
    "LICENSE": "LICENSE",
}


def git(repo: str, *args: str) -> bytes:
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if done.returncode != 0:
        sys.exit("git %s failed: %s" % (" ".join(args), done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout


def load_scanner(source: bytes):
    """Import the scanner from a temporary copy, without leaving bytecode behind."""
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "scan_weak_crypto.py")
        with open(copy, "wb") as fh:
            fh.write(source)
        spec = importlib.util.spec_from_file_location("scan_weak_crypto_upstream", copy)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    return module


def rule_pack(module) -> dict:
    samples: dict = {}
    for entry in module._SAMPLES:
        slot = samples.setdefault(entry[0], {"match": [], "nomatch": []})
        slot["match"].extend(entry[1])
        if len(entry) > 2:
            slot["nomatch"].extend(entry[2])
    rules = []
    for name, kind, meaning, regex in module._RULES:
        slot = samples.get(name, {"match": [], "nomatch": []})
        rules.append({"name": name, "kind": kind, "meaning": meaning, "regex": regex,
                      "match": slot["match"], "nomatch": slot["nomatch"]})
    unknown = sorted(set(samples) - {r["name"] for r in rules})
    if unknown:
        sys.exit("sample lines for rules that do not exist: %s" % ", ".join(unknown))
    markers = [{"name": name, "kind": kind, "meaning": meaning} for name, kind, meaning in module._PSEUDO]
    return {"version": module.VERSION, "rules": rules, "markers": markers, "quote": module.Q,
            "max_line": module.MAX_LINE, "default_excludes": list(module.DEFAULT_EXCLUDES)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="a checkout of weak-crypto-scan")
    ap.add_argument("--ref", required=True, help="the tag to read, for example v1.0.1")
    args = ap.parse_args()

    commit = git(args.repo, "rev-parse", "--verify", args.ref + "^{commit}").decode().strip()
    date = git(args.repo, "log", "-1", "--format=%cs", commit).decode().strip()

    pack = rule_pack(load_scanner(git(args.repo, "show", "%s:%s" % (commit, SCANNER))))
    if args.ref.startswith("v") and args.ref[1:] != pack["version"]:
        sys.exit("tag %s holds scanner version %s" % (args.ref, pack["version"]))

    os.makedirs(DEST, exist_ok=True)
    with open(os.path.join(DEST, "rules.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(pack, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    for src, name in COPIES.items():
        with open(os.path.join(DEST, name), "wb") as fh:
            fh.write(git(args.repo, "show", "%s:%s" % (commit, src)))
    source = {"repository": REPOSITORY, "ref": args.ref, "commit": commit, "commit_date": date,
              "version": pack["version"]}
    with open(os.path.join(DEST, "source.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(source, fh, indent=1)
        fh.write("\n")
    print("weak-crypto-scan %s (%s, %s): %d rules, %d markers, %d sample lines" % (
        pack["version"], args.ref, commit[:7], len(pack["rules"]), len(pack["markers"]),
        sum(len(r["match"]) + len(r["nomatch"]) for r in pack["rules"])))


if __name__ == "__main__":
    main()
