---
title: Are shortid, uniqid and nanoid safe for tokens and OTPs?
description: Is shortid, uniqid, cuid or nanoid safe for an OTP or reset token? How to tell a library built for secrets from one built for uniqueness, and the fix.
languages: JavaScript, TypeScript
related: MATH_RANDOM, UUID_V1, CSPRNG_GOOD, LODASH_RANDOM, DATE_TOKEN, CRYPTO_FN
cwe: CWE-338
---

`RANDOM_LIB` fires on a `require('...')` or an `import ... from '...'` of a library that makes random values, IDs, tokens or one-time codes: `shortid`, `uniqid`, `cuid`, `nanoid`, `chance`, `random-js`, `randomstring`, `crypto-random-string`, `otp-generator`, `otplib`, `speakeasy` and about twenty more. The rule's kind is `review`. An import says nothing about how the library makes its values, or what the code does with them. In short: `nanoid` and `crypto-random-string` are built to be unguessable; `shortid`, `uniqid` and `cuid` are not safe for secrets.

For each hit, two questions: is the value a secret, or does someone gain by predicting it? If so, is the library's generator built to be unguessable in the version that is installed?

## When a hit is a finding

- The library only promises uniqueness, or uses a plain pseudo-random generator, and its output becomes a secret: an OTP, a verification or reset code, a session or API token, a temporary password, an invite code, a voucher or gift-card code with money value.
- Its output names a file or URL that is the only protection on a resource, or is an ID where knowing it is enough to read the record.

## When it is harmless

- The value is not a secret: fake names and addresses for test data, display IDs, non-secret request IDs.
- The library is built to be unguessable and the installed version says so in its documentation.

## What to check

Libraries fall into groups. Some are built to be unguessable (`nanoid`, `crypto-random-string`). Some are not: `shortid`'s documentation says its IDs are not cryptographically secure, `cuid` is marked as deprecated for security reasons, and `uniqid` builds its IDs from the time, the process ID and the MAC address. Some are plain pseudo-random generators (`chance`). Some let the caller pick the engine (`random-js`), so check which engine the code passes. Some changed their source of randomness between versions. So read the installed version in the lock file, then that version's own documentation, before you call it either way:

```bash
grep -A2 '"node_modules/shortid"' package-lock.json
```

This works for npm lock files of version 2 or later. With an older lock file, yarn or pnpm, look the package up in that file, or run `npm ls shortid`.

A short value is a second weakness. Six digits from a perfect generator still fall to guessing when nothing limits attempts, so check for an attempt limit and an expiry next to an OTP generator.

## What to do instead

For a secret, take the value from the platform's secure generator:

```js
const crypto = require('node:crypto');

const inviteCode = crypto.randomBytes(16).toString('base64url');
```

If the code format changes, accept the old codes for a period, issue only new ones, then remove the old.

## What the rule cannot see

- Subpath imports are not matched: `import { nanoid } from 'nanoid/non-secure'` is missed, though nanoid's documentation calls that the non-secure version.
- A dynamic `import('nanoid')` and Python packages are not matched.
- The `uuid` package is listed only through `uuid/v1`. Its v1 calls are under `UUID_V1`.

## References

- [Nano ID documentation, Security section](https://github.com/ai/nanoid)
- [shortid README](https://github.com/dylang/shortid)
- [cuid README](https://github.com/paralleldrive/cuid)
- [uniqid README](https://github.com/adamhalasz/uniqid)
- [Node.js crypto.randomBytes()](https://nodejs.org/api/crypto.html)
- [CWE-338: Use of Cryptographically Weak PRNG](https://cwe.mitre.org/data/definitions/338.html)
