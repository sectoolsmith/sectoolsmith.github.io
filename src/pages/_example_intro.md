---
title: Example report: a weak-crypto review of a Node.js service
description: A complete report written by Claude with the weak-crypto-scan skill. 41 scanner hits on a sample Node.js service became 8 findings, each with file and line.
crumb: Example report
---

This is one complete answer, as Claude wrote it with the skill. The request, in short: "We have a pen test coming up in two weeks. Tell me where we're using weak or outdated crypto, with what to fix first." Its full wording is in the test case's [`prompt.md`]({{blob}}/evals/node-service-audit/prompt.md). The code is `shop-api`, a sample Node.js service of 22 files that ships with the repository as a test case. The scanner gave 41 raw hits, and the report has 8 findings.

The report is copied without edits from [`examples/shop-api-crypto-review.md`]({{blob}}/examples/shop-api-crypto-review.md) at version {{version}}. It was written on 5 December 2026 by Claude Fable 5.2, with an earlier version of the skill. The repository holds [three more examples]({{blob}}/examples/README.md), among them a short answer to a quick question and a review of three repositories at once. [How the report was checked](#how-the-report-was-checked) follows the report.

## How the report was checked

A separate Claude session checked the report against the sample project and a checklist of 20 points. It saw the report and the code, but not the skill. All 20 checks passed, and each of the 55 file-and-line references in the report was exact. The reviewer also noted the following, and all of it is left in:

{{example-notes}}

Passing a checklist is not the same as being flawless. Read the report as an example of the form and the depth to expect, and check a report on your own code in the same way.
