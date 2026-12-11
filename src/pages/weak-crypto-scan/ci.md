---
title: Check pull requests for new weak-crypto hits
description: A GitHub Actions job, and plain shell for other CI systems, that scans a pull request's base and head with weak-crypto-scan and reports only the hits it adds.
crumb: Check pull requests
---

A scan of a whole repository reports everything that was ever written there. A pull request needs a narrower answer: what does this change add? The scanner's `--diff` option gives that answer by comparing two scans.

## How the check works

1. Scan the base branch of the pull request.
2. Scan the head of the pull request.
3. Compare the two results and keep the rows that appeared, marked `+`.
4. Keep the rows of the kind `weak`, and print them.

Both scans read git objects, so nothing is checked out a second time and the job needs no build. The same code on a different line of the same file counts as the same hit, so moving code within a file is not reported. Code moved to another file, and every hit in a renamed file, show up as new.

## GitHub Actions

A job to start from:

```yaml
name: weak-crypto
on: pull_request
permissions:
  contents: read
jobs:
  new-hits:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
      - name: Get the scanner
        run: curl -fsSLo "$RUNNER_TEMP/scan.py" {{raw}}/skills/weak-crypto-scan/scripts/scan_weak_crypto.py
      - name: Weak-crypto hits that this pull request adds
        run: |
          python3 "$RUNNER_TEMP/scan.py" . --ref "origin/$GITHUB_BASE_REF" --out "$RUNNER_TEMP/base.tsv" > "$RUNNER_TEMP/base.log" || { cat "$RUNNER_TEMP/base.log"; exit 1; }
          python3 "$RUNNER_TEMP/scan.py" . --ref HEAD --out "$RUNNER_TEMP/head.tsv" > "$RUNNER_TEMP/head.log" || { cat "$RUNNER_TEMP/head.log"; exit 1; }
          python3 "$RUNNER_TEMP/scan.py" --diff "$RUNNER_TEMP/base.tsv" "$RUNNER_TEMP/head.tsv" | awk -F'\t' '$1 == "+" && $4 == "weak"' > "$RUNNER_TEMP/new.tsv"
          if [ -s "$RUNNER_TEMP/new.tsv" ]; then
            cat "$RUNNER_TEMP/new.tsv"
            echo "::warning::This pull request adds weak-crypto hits (listed above). They are leads: fix them, or say in the pull request why they are harmless."
          fi
```

What the parts do:

- `fetch-depth: 0` fetches the whole history, so that the base branch is there to be read. If the base branch is missing, its scan is skipped and the step fails.
- Each scan's summary goes to a log file. When a scan fails or skips the repository, the step prints that summary, which names the reason (for example `SKIPPED: ref origin/main not found`), and stops.
- The scanner is one file, fetched from release {{version}}. The job installs nothing else.
- The result files go to the runner's temporary folder, outside the repository.
- The job only reads the repository, so `contents: read` is all the permission it needs.

A row of the output looks like this, with the columns sign, repository, rule, kind, path, line and text:

```text
+	shop-api	TLS_OFF	weak	src/mailer.js	4	const agent = new https.Agent({ rejectUnauthorized: false });
```

## Why it warns and does not fail

The job prints a warning and stays green, on purpose. A hit is a lead, not a finding: MD5 as a cache key is a `weak` hit and harmless. There is no comment yet that accepts one line, so a failing check would leave no way out for a harmless hit except to change the workflow.

A reviewer who sees the warning has two honest answers: fix the line, or say in the pull request why it is harmless. The [rule pages](/weak-crypto-scan/rules/) list the harmless cases for each rule.

## If you want it to block

Some rules have few harmless cases in application code. A check can fail on those alone and warn on the rest. Add this to the end of the last step:

```bash
python3 "$RUNNER_TEMP/scan.py" --diff "$RUNNER_TEMP/base.tsv" "$RUNNER_TEMP/head.tsv" | awk -F'\t' '$1 == "+" && ($3 == "TLS_OFF" || $3 == "JWT_NONE" || $3 == "PRIVKEY")' > "$RUNNER_TEMP/block.tsv"
if [ -s "$RUNNER_TEMP/block.tsv" ]; then
  echo "::error::This pull request adds hits of rules that block (TLS_OFF, JWT_NONE, PRIVKEY)."
  exit 1
fi
```

Pick the rules to suit your code, and expect to maintain the list. Test fixtures are the usual false alarm: a private key in a test folder fires `PRIVKEY`. Leave such paths out of both scans with `--exclude '**/test/**'`, or the check will block a harmless change one day.

## Pin the scanner

The address in the job names the tag `{{tag}}`. A tag can be moved by whoever controls the repository. To make the fetched file immutable, put a full commit hash in the address in place of the tag. Update the address when you move to a newer release, and read the [changelog](/weak-crypto-scan/changelog/) first: a release that adds rules also adds hits.

## Other CI systems

Nothing in the job is specific to GitHub apart from the two environment variables and the `::warning::` line. In any system with git, Python 3.9 or newer and a clone of the repository:

```bash
set -e
BASE_BRANCH=main
git fetch --no-tags origin "+refs/heads/$BASE_BRANCH:refs/remotes/origin/$BASE_BRANCH"
curl -fsSLo /tmp/scan.py {{raw}}/skills/weak-crypto-scan/scripts/scan_weak_crypto.py
python3 /tmp/scan.py . --ref "origin/$BASE_BRANCH" --out /tmp/base.tsv > /tmp/base.log || { cat /tmp/base.log; exit 1; }
python3 /tmp/scan.py . --ref HEAD --out /tmp/head.tsv > /tmp/head.log || { cat /tmp/head.log; exit 1; }
python3 /tmp/scan.py --diff /tmp/base.tsv /tmp/head.tsv | awk -F'\t' '$1 == "+" && $4 == "weak"'
```

Set `BASE_BRANCH` to the branch the change will merge into. Many CI systems make a shallow clone of one branch by default, and then the base branch is missing. The `git fetch` line fetches it under the name the scan reads, and stops the script if it does not exist. Without that line the first scan stops the script instead, and its summary says `SKIPPED: ref origin/main not found`. Keep the `|| { ...; exit 1; }` part of both scan lines: it prints that summary before the script stops. Keep `set -e` too, or stop the script on a failed scan in some other way: a failed scan still writes an output file with only the header row, and a comparison against that file reports every weak hit in the repository as new.

## What the check does not do

- It does not judge the hits. That takes reading: see the [triage guide](/weak-crypto-scan/guide/).
- It does not write SARIF or annotate lines in the pull request. The output is tab-separated text in the job log.
- It does not give one row for each added copy. When a change adds more copies of a line that already has a hit in the same file, there is one row, and it names the line of the first copy.
- It does not look at code the pull request did not touch. For the state of the whole repository, [run a full scan](/weak-crypto-scan/usage/).
- It does not scan dependencies or git history. Use a dependency scanner and a secret scanner for those: see [Compared with other tools](/weak-crypto-scan/compare/).

The job log is as visible as the rest of your CI. The scanner masks secret-looking values in the lines it prints, on a best-effort basis: see [Secrets in the output](/weak-crypto-scan/usage/#secrets-in-the-output).
