---
title: _.sample, _.shuffle and _.random for codes and prize draws
description: _.random, _.sample and _.shuffle in lodash draw on Math.random(). When a hit is a weak code or an unfair draw, when it is harmless, and the randomInt fix.
languages: JavaScript, TypeScript
related: MATH_RANDOM, RANDOM_LIB, CSPRNG_GOOD, CRYPTO_FN, DATE_TOKEN
cwe: CWE-338
---

`LODASH_RANDOM` finds calls to `_.random(`, `_.sample(`, `_.sampleSize(` and `_.shuffle(`. lodash builds these helpers on `Math.random()`, which is not a cryptographically secure generator, so they inherit its weakness. Two patterns are worth a look: a code or password built by calling `_.sample(chars)` in a loop, and a shuffle that decides who wins something.

The rule's kind is `review`, and most hits are harmless. The question for each hit is whether the value is a secret, or whether someone gains by predicting it.

## When a hit is a finding

- The result becomes an OTP, a verification or reset code, a token, a temporary password, or an invite, voucher or gift-card code with money value.
- It decides a shuffle or a draw with money or fairness at stake: a prize draw, a lottery, a card game.

A short code is a second weakness. Six digits from a perfect generator still fall to guessing when nothing limits attempts, so check for an attempt limit and an expiry too.

## When it is harmless

- Picking a banner, a tip or a sample of records, shuffling a carousel, A/B bucketing, jitter.
- Test data and seed scripts.

## What to do instead

Draw each character or swap with `crypto.randomInt`, which gives a uniform integer below the bound from the secure generator:

```js
const { randomInt } = require('node:crypto');

const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
let code = '';
for (let i = 0; i < 12; i++) code += alphabet[randomInt(alphabet.length)];

function secureShuffle(items) {
  const a = [...items];
  for (let i = a.length - 1; i > 0; i--) {
    const j = randomInt(i + 1);
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
```

`secureShuffle` is the Fisher-Yates shuffle with the secure generator in place of `Math.random()`. In a browser, take the random values from `crypto.getRandomValues()` instead. `%` on its own can make some results more likely than others. First discard any value at or above the largest multiple of the range that is no more than the number of values the type has, and draw again; then take `%`. For a byte and a range of 6, that means discarding 252 and above. Use a type with at least as many values as the range. If the format of an issued code changes, accept the old codes for a period, issue only new ones, then remove the old.

## What the rule cannot see

- It needs the `_.` prefix. `lodash.sample(list)` is not matched.
- Per-method imports are not matched: after `import random from 'lodash/random'`, a call to `random(1, 9)` is missed.
- It matches any object bound to `_` with these method names, whatever library that is.

## References

- [Node.js crypto.randomInt()](https://nodejs.org/api/crypto.html)
- [MDN: Math.random()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/random)
- [CWE-338: Use of Cryptographically Weak PRNG](https://cwe.mitre.org/data/definitions/338.html)
