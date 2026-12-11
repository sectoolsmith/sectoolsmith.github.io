---
title: Date.now() or md5(uniqid()) as a reset token
description: Reset tokens built from Date.now(), time() or md5(uniqid()) can be guessed. When a clock-based token is a finding, when it is harmless, and what to use.
languages: JavaScript, TypeScript, PHP, Python
related: MATH_RANDOM, MD5_CALL, HASH_OTHER, CSPRNG_GOOD, CRYPTO_FN, PHP_CRYPTO
cwe: CWE-341, CWE-330
---

`DATE_TOKEN` finds two shapes. The first is a name like `token`, `otp`, `secret`, `password`, a reset, verification or invite code, or an activation value, assigned from the clock: `Date.now()`, `getTime()`, `.unix()`, `.valueOf()` or `new Date()`. The second is a hash fed with the clock, whatever the name: `md5(uniqid())`, `sha1(microtime())`, `createHash('sha256').update(email + Date.now())`, `hashlib.sha1(str(time.time()).encode())`.

A timestamp is guessable to within a small window, and hashing it does not widen that window. Mixing in an email address or a user ID does not help either, because those are known too. The rule's kind is `review`. The question for each hit: is the result used as a secret, or does someone gain by predicting it?

## When a hit is a finding

- The value is a password-reset or verification code, a session or API token, an invite or activation code, or a temporary password.
- It names a file or URL that is the only protection on a resource.

A reset token that anyone can compute from an email address and the rough time of the request is the most serious case: an anonymous attacker can take over the account. A missing limit on wrong guesses makes it worse.

## When it is harmless

- The hash only has to be unique: a file name, an upload key, a cache-busting key.
- The name matches but the value is a time, not a token: `tokenExpiry = Date.now() + 3600000`, `passwordResetAt = Date.now()`.
- Tests and fixtures.

## What to do instead

Take the token from the secure generator and keep the time in a field of its own:

```js
const crypto = require('node:crypto');

const resetToken = crypto.randomBytes(32).toString('base64url');
const resetTokenExpiresAt = Date.now() + 15 * 60 * 1000;
```

The expiry line fires this rule again, and that hit is harmless. In PHP use `bin2hex(random_bytes(32))`; in Python, `secrets.token_urlsafe(32)`. Tokens already issued can keep working until they expire while only the new kind is issued.

## What the rule cannot see

- A timestamp stored first and used later: `const stamp = Date.now()` followed by `token = 'x' + stamp` on another line is missed.
- In Python, a time used without a hash, such as `reset_token = str(time.time())`, is missed.
- Names outside its list: `sessionId = Date.now()` and `apiKey = 'k' + Date.now()` are missed.
- A bare `$token = uniqid()` in PHP does not fire this rule; `PHP_CRYPTO` lists it. A bare `$token = time();` fires no rule at all.
- In Python, a hash of `datetime.now()` is missed. With MD5 or SHA-1 the line shows up only as `PY_HASH`, and with SHA-256 or SHA-512 no rule fires.

## References

- [Node.js crypto.randomBytes()](https://nodejs.org/api/crypto.html)
- [PHP random_bytes()](https://www.php.net/manual/en/function.random-bytes.php)
- [CWE-341: Predictable from Observable State](https://cwe.mitre.org/data/definitions/341.html)
