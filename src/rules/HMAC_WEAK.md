---
title: crypto.createHmac('sha1', key) and HMAC-SHA1 in Node.js
description: crypto.createHmac('sha1') and createHmac('md5') in Node.js: why HMAC-SHA1 is usually rated Low, when the key or the check makes it worse, and the SHA-256 fix.
languages: JavaScript, TypeScript
related: SIG_ALG_WEAK, KEY_LITERAL, SIG_COMPARE, TIMING_GOOD, HASH_SHA1, HASH_OTHER
cwe: CWE-327
---

`HMAC_WEAK` finds calls to `crypto.createHmac('sha1', key)` and `crypto.createHmac('md5', key)`. The rule's kind is `weak` because the hashes underneath are, but HMAC-MD5 and HMAC-SHA1 are not broken the way bare MD5 and SHA-1 are: HMAC does not rely on collision resistance. The question for each hit is whether the key, the comparison or the surrounding check is weak, because that is where the real damage usually is.

## When a hit is a finding

- **On its own it rates Low.** A SHA-1 HMAC on an internal integration is the typical case. It should still move to SHA-256 when the code is next touched.
- **The key is weak.** A literal in the source (`KEY_LITERAL`), an environment variable with a literal fallback (`SECRET_DEFAULT`), or a short guessable value. That is a finding of its own and usually the bigger one.
- **The check around it is weak.** The result is compared with `===` (`SIG_COMPARE`), the handler accepts a request with no signature header, or it signs a re-serialised object instead of the raw body. For a public webhook that marks orders paid, those are rated far above the hash.

## When it is harmless

- A provider's API dictates HMAC-SHA1 for its webhooks or request signing. Report it as forced by a third party and name the provider, and check whether the provider already offers SHA-256.
- Tests and sample code that do not ship.

## What to do instead

Use `createHmac('sha256', key)` with a key loaded from the environment or a secret manager, and compare in constant time:

```js
const crypto = require('node:crypto');

function verifySignature(rawBody, header, key) {
  if (typeof header !== 'string') return false;
  const expected = crypto.createHmac('sha256', key).update(rawBody).digest();
  const received = Buffer.from(header, 'hex');
  return received.length === expected.length && crypto.timingSafeEqual(received, expected);
}
```

Changing the algorithm changes the signature format that both sides exchange. Migrate: accept both for a period, send only the new one, then remove the old.

## What the rule cannot see

- `createHmac('SHA1', key)` in capitals, and an algorithm passed in a variable. Both still appear under `HASH_OTHER`.
- HMAC in other languages: Python's `hmac.new(key, msg, hashlib.sha1)` is under `PY_HASH`, and names such as `HmacSHA1` or `HMAC-SHA1` under `SIG_ALG_WEAK`.

## References

- [RFC 6151: Updated Security Considerations for the MD5 Message-Digest and the HMAC-MD5 Algorithms](https://www.rfc-editor.org/rfc/rfc6151.html)
- [RFC 6194: Security Considerations for the SHA-0 and SHA-1 Message-Digest Algorithms](https://www.rfc-editor.org/rfc/rfc6194.html)
- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
