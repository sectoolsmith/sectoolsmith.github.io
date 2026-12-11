---
title: Crypto code review with Claude: the weak-crypto-scan skill
crumb: Use it with Claude
description: What the weak-crypto-scan skill makes Claude do: run the scanner, read each hit in context, sort findings from harmless hits and write a report.
---

The scanner gives leads. The skill is a set of instructions that tells Claude, or another agent that loads skills, how to turn those leads into findings: what to scan, how to read a hit in context, what counts as a finding, and how to write the result up.

## What the skill adds

Asked to look for weak cryptography without any help, a capable model reads the code and finds a good part of it. The skill is for what that leaves open:

- **Coverage you can state.** The scanner covers a hundred repositories at the branch that ships, and its summary says what was read and what was not.
- **Secrets stay out of the report.** Secret-looking values are masked before they reach a results file or the agent's context.
- **One method for what counts as a finding.** Every hit is judged by the same three questions and gets one of four verdicts.
- **The same report structure every time**, so that two reviews can be compared.

The skill is installed as a Claude Code plugin, as a skill folder or as an upload: see [Install](/weak-crypto-scan/install/).

## How to ask

Ask in your own words. The skill is picked up for requests like these:

- "Go through `api/` and tell me where we use weak or outdated crypto. I need a report with what to fix first."
- "Are we still using MD5 or SHA-1 anywhere in this service?"
- "All our backend repos are cloned under `~/work/services`. Check what is on each main branch for hardcoded keys and switched-off TLS verification."
- "We need a cryptography inventory for the post-quantum readiness questionnaire."

## A quick question gets a short answer

A narrow question deserves a narrow answer. For something like "are we still using MD5 or SHA-1 in this service?" the skill tells Claude to run the normal scan, pull the hits that concern the question, read each one in context, and reply in the conversation: the direct answer first, then each place with a line on whether it matters and why, then what was checked and what could not be seen.

The reading does not shrink. "MD5 is used here" is not an answer until it is clear what the hash protects. What is left out is the full report, the fix instructions and the notes on method, which Claude offers instead of including.

## What Claude does in a full review

For an audit, a review or a report, the skill sets out six steps.

### 1. Settle the scope

Three choices decide what the result means: which code, which commit, and whether to fetch first. The defaults are the folder that holds the repositories, the remote's default branch as last fetched, and no fetch. When the request leaves these open, Claude takes the defaults and says in the report which commit was scanned.

### 2. Run the scanner

One run over the whole folder gives one summary and one results file, written outside the repositories. The options are the ones on the page [Use the scanner](/weak-crypto-scan/usage/).

### 3. Read the summary before the hits

The summary shows whether the scan covered what was meant: failed and skipped targets, a default branch with almost no files, a clone that has not fetched for weeks, a language without rules. A repository that was not covered is never reported as clean.

### 4. Triage

This is where most of the time goes. Claude reads the [triage guide](/weak-crypto-scan/guide/), then takes one rule at a time:

- Hits of the kind `weak` are all read. Hits of the kind `review` are filtered first, and `inventory` hits show where to read whole files.
- The same helper pasted into many repositories is judged once and listed with every location.
- Code is read at the commit that was scanned, with `git show`, not from the working copy.
- A file with a hardcoded key is read through the scanner's `--mask`, so that the value does not land in the agent's context.

For every hit, Claude has to be able to answer three questions:

1. **What does it protect?** A password, a session, a payment callback, a download link, or nothing at all.
2. **Who can reach it?** An unauthenticated endpoint, a logged-in user, another internal service, or only a developer's laptop.
3. **What does an attacker gain?** Forge a token, recover a password, read data in transit, predict a code. If the honest answer is "nothing", it is not a finding.

### 5. Check what a regex cannot see

A pattern scan of one commit leaves gaps, and the skill names the ones worth closing:

- **Another branch.** If fixes may be waiting on a staging or release branch, that branch is scanned too and the two results are compared. A finding fixed on a branch that has not shipped is still live.
- **Dependencies.** Old cryptography often sits in a library. Claude reads the versions of crypto-related packages from the lock files and looks them up in a live advisory source, such as `npm audit`, `pip-audit` or `osv-scanner`. Advisory numbers and fixed versions are not quoted from memory.
- **The team's own shared library.** Token, password and encryption helpers often live in a library that the same organisation maintains. Claude finds the commit the service pins in its lock file and scans the library at that commit, not at its default branch. The page [Use the scanner](/weak-crypto-scan/usage/#a-library-of-your-own-that-the-service-depends-on) shows how.
- **Key and secret files.** Keystores are binary, and env files hold secrets without any crypto keyword, so tracked files are also listed by name. File names and key names are reported, never values.
- **Whether a committed secret is live.** That decides the severity and usually cannot be known from the code. The question goes to the owner.
- **Settings outside the code.** TLS policy on a load balancer, database TLS flags and the key sizes of deployed certificates are named as not covered, unless they were checked another way.

### 6. Report

The report leads with the verified findings by severity. Raw hit counts go in a coverage note at the end. Each finding has its location, what the code does, what an attacker gains, the fix, and how it was checked. If the project has a report format of its own, Claude uses that. Otherwise it uses the template that ships with the skill.

## The four verdicts

Every hit that was read gets one verdict.

| Verdict | Meaning |
|---|---|
| Finding | weak, and it protects something. Rated with the severity guide |
| Forced by a third party | a provider's API demands MD5 or SHA-1 signatures, or an old server only speaks a legacy cipher. Reported apart, with the constraint named |
| Not a finding | no security purpose, test or sample code, dead code. Kept as a count with the reason, so the reader can see it was looked at |
| Needs the owner | the code cannot settle it, for example whether a committed key is still in use. The report says exactly what is unknown |

The rule the skill sets is short: never report a weakness that was not read in context, and never raise a severity to make a report look fuller.

## What a report looks like

The template has these sections, in this order: a summary with counts by severity, the findings, what is forced by a third party, open questions for owners, what was checked and is not a finding, dependencies, anything noticed outside cryptography, coverage, and a recommended order of work.

Four answers from test runs are in the repository exactly as they were written, with what a reviewer found wrong with them: [examples]({{blob}}/examples/README.md). One of them, written with an earlier version of the skill, is the report whose findings are listed on the [overview](/weak-crypto-scan/#from-41-raw-hits-to-8-findings). It can also be read on this site: [an example report](/weak-crypto-scan/example-report/).

## How secrets are handled

- The scanner masks secret-looking values (`<redacted:N>`) in its output. Masking is pattern-based and best effort, so the output file is still treated as sensitive.
- A secret is referred to by where it is and what it is called, such as `config/app.js:12` or "the `JWT_SECRET` fallback". Its value is never pasted into a report, a ticket, a commit message or a reply, not even partly.
- Files that hold secrets are read through `--mask`.

Keep one thing in mind with any AI agent: what it reads goes to its model provider, as with any other task you give it. The scanner itself sends your code nowhere. More on this under [Secrets in the output](/weak-crypto-scan/usage/#secrets-in-the-output).

## How long it takes

The scanner takes seconds for a repository. A full review by Claude took 12 to 27 minutes in the four test runs behind the examples, and those projects are very small. A review by an agent uses model time, which you pay for in the usual way.

## Can Claude not do this without a skill?

On small projects, mostly yes. In the project's first test round (three cases, one run each) Claude found nearly every planted weakness on its own: 30 of 32 checks passed without the skill and 31 with it, which is within noise, and in two places the runs without the skill dug deeper. The one check that separated them was about secrets: the report written without the skill quoted the first characters of two hardcoded values, and the one written with it gave file and line only.

What the skill is for is the part small samples cannot show, which is the list at the top of this page.

## You do not need Claude for any of this

The scanner is an ordinary command-line tool, and the [triage guide](/weak-crypto-scan/guide/) is written so that a person can follow it too. The [rule pages](/weak-crypto-scan/rules/) say for each rule when a hit matters and what to do instead.
