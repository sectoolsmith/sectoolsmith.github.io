---
title: Is Math.random() safe for tokens, OTPs and passwords?
description: Math.random() is not a secure generator. When a Math.random() hit is a real token, OTP or password problem, when it is harmless, and the crypto.randomInt fix.
languages: JavaScript, TypeScript
related: LODASH_RANDOM, RANDOM_LIB, DATE_TOKEN, UUID_V1, PSEUDO_RANDOM, CSPRNG_GOOD
cwe: CWE-338
---

`MATH_RANDOM` lists every call to `Math.random()`. Most of them are harmless, which is why the rule's kind is `review`. `Math.random()` is not a cryptographically secure generator: someone who sees enough of its output can work out what comes next. The question for each hit is whether the value is a secret, or whether someone gains by predicting it.

## When a hit is a finding

- The value becomes a one-time code, a verification or password-reset code, a session or CSRF token, an API key, a temporary password, or an invite, voucher or gift-card code with money value.
- The value is a file name or URL that is the only thing protecting a resource (an "unguessable link").
- The value is an ID that doubles as authorisation, where knowing the ID is enough to read the record.
- It decides a shuffle or a draw with money or fairness at stake.

A short code is a second weakness on top of the generator. Six digits from a perfect generator still fall to guessing when nothing limits attempts, so check for an attempt limit and an expiry while you are there.

## When it is harmless

- Jitter and backoff, sampling, A/B bucketing, animation and other UI effects.
- Test data, picking a server, non-secret request IDs.

## When there are many hits

In a large JavaScript codebase this rule can give hundreds of hits. Pull the ones that sit near security words first, then skim the rest by path:

```bash
awk -F'\t' '$2 == "MATH_RANDOM"' hits.tsv | grep -iE 'token|otp|passw|secret|code|key|reset|verif|session|salt|nonce|invite|voucher|coupon'
```

UI, animation, test and seed-data paths almost never hold a finding.

## What to do instead

Use the platform's secure generator. In Node.js:

```js
const crypto = require('node:crypto');

const otp = crypto.randomInt(0, 1000000).toString().padStart(6, '0');
const token = crypto.randomBytes(32).toString('hex');
const id = crypto.randomUUID();
```

In a browser, use `crypto.getRandomValues()`. If the same repository already has `CSPRNG_GOOD` hits, the team knows the right call and the fix is usually one line.

## What the rule cannot see

- **A call through another name.** `const rnd = Math.random` followed by `rnd()` is not matched, and neither is `Math['random']()`.
- **Other generators.** lodash helpers are under `LODASH_RANDOM`, random and ID libraries under `RANDOM_LIB`, and tokens made from the clock under `DATE_TOKEN`.

## References

- [MDN: Math.random()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/random)
- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
- [CWE-338: Use of Cryptographically Weak PRNG](https://cwe.mitre.org/data/definitions/338.html)
