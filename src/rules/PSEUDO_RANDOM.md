---
title: crypto.pseudoRandomBytes in Node.js: deprecated, and the fix
description: crypto.pseudoRandomBytes is a deprecated Node.js call. When a hit matters for keys and tokens, when it is harmless, and the one-line randomBytes fix.
languages: JavaScript, TypeScript
related: CSPRNG_GOOD, MATH_RANDOM, RANDOM_LIB, CIPHER_IV, STATIC_IV
cwe: CWE-477
---

`PSEUDO_RANDOM` finds every mention of `crypto.pseudoRandomBytes`. The Node.js documentation deprecates it, together with the undocumented aliases `crypto.prng()` and `crypto.rng()`, in favour of `crypto.randomBytes()`, and says it might be removed in a future release. The rule's kind is `weak`: a hit is usually worth changing, or needs a stated reason to stay.

The same documentation says that in recent versions of Node.js there is no difference between the two calls. On the current release, `crypto.pseudoRandomBytes === crypto.randomBytes` is `true`. So the question for each hit has two parts: are these bytes a secret, and which Node.js version runs this code?

## When a hit is a finding

- The bytes are a secret, such as a key, an IV, a salt, a token or a one-time code, and the code runs on an old Node.js release, or you cannot tell which release runs it. The documentation describes the two calls as the same only in recent versions, so do not rely on an older runtime giving secure bytes under this name.
- The call sits on a path that has to keep working across upgrades. A deprecated function can be removed, and the code then fails at the call.

## When it is harmless

- The bytes are not a secret: test data, a non-secret request ID, jitter.
- The code runs on a current Node.js release, where the call is the same function as `randomBytes`. It is still a deprecated call, so rate it low and replace it when the file is next touched.
- Tests, fixtures and sample code that do not ship.

## What to do instead

Replace the name. The arguments and the return value stay the same:

```js
const crypto = require('node:crypto');

const salt = crypto.randomBytes(16);
```

No stored data or wire format changes. To see whether a running service still reaches such a call, start it with `node --pending-deprecation`: the first use prints a `DEP0115` deprecation warning, and `--trace-deprecation` adds the stack.

## What the rule cannot see

- It matches the word `pseudoRandomBytes` anywhere, so a comment that mentions it and a file in another language are listed too.
- It does not match the aliases `crypto.prng(` and `crypto.rng(`, which the documentation deprecates under the same entry. Search for them by hand.

## References

- [Node.js deprecations: DEP0115](https://nodejs.org/api/deprecations.html)
- [Node.js crypto.randomBytes()](https://nodejs.org/api/crypto.html)
- [CWE-477: Use of Obsolete Function](https://cwe.mitre.org/data/definitions/477.html)
