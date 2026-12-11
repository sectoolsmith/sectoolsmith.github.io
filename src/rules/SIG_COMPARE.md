---
title: HMAC signature compared with == or ===: is it safe?
description: An HMAC signature or hash compared with ==, ===, equals or strcmp: when it is a timing or forgery finding, when it is harmless, and the constant-time fix.
languages: JavaScript, TypeScript, Python, PHP, Java, Kotlin, C#, Go, Ruby
related: TIMING_GOOD, SIGN, KEY_LITERAL, SECRET_DEFAULT, HMAC_WEAK, KDF
cwe: CWE-208, CWE-347
---

`SIG_COMPARE` fires when an HMAC signature or another value named like a signature, digest, checksum or hash is compared with `==`, `===`, `!=`, `!==`, `.equals(`, `strcmp(`, `bytes.Equal(` or `SequenceEqual(`. It also fires when the result of a hash call is compared directly, as in `md5($pass) == $row['password']`. Is it safe? Not quite: such a comparison is not constant time, so replace it with a constant-time one. The bigger question is often whether the signature is checked at all. The rule's kind is `review`, and each hit raises those two questions.

## When a hit is a finding

1. **Is the comparison constant time?** If not, it is a timing side channel. It is real but hard to exploit over a network, so usually Medium or Low.
2. **Is the signature verified at all, and over the right bytes?** Check that the handler rejects a request when the signature header is missing, that it signs the raw request body and not a re-serialised object, and that the key is not a literal. These matter more than the timing. A webhook that skips the check when the header is absent is High, and Critical when a forged call marks an order paid or moves money.

- In PHP, `==` on hex digests is also subject to type juggling: `"0e123" == "0e456"` is true. Treat a loose comparison of hashes in PHP as a finding in its own right.
- When a hash of a password is compared, the comparison is the smaller problem. The fast hash is the finding: see `KDF`.

## When it is harmless

- Comparing a hash for de-duplication or caching, as in `fileHash === existingHash`.
- `sign` in a maths or finance sense, and `signature` meaning a signature image in the UI.

## What to do instead

Use the language's constant-time compare, and reject an empty or missing header before you compute anything:

```js
const crypto = require('node:crypto');

function verifyWebhook(rawBody, header, secret) {
  if (typeof header !== 'string' || header === '') return false;
  const expected = crypto.createHmac('sha256', secret).update(rawBody).digest();
  const received = Buffer.from(header, 'hex');
  return received.length === expected.length && crypto.timingSafeEqual(received, expected);
}
```

```python
import hashlib, hmac

def verify_webhook(raw_body: bytes, header: str, secret: bytes) -> bool:
    if not header:
        return False
    expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header.encode())
```

Node's `timingSafeEqual` throws when the two buffers differ in length, hence the length check. Python's `compare_digest` raises an error on a non-ASCII string, hence the bytes. The others are `hash_equals` in PHP, `MessageDigest.isEqual` in Java, `hmac.Equal` or `subtle.ConstantTimeCompare` in Go and `CryptographicOperations.FixedTimeEquals` in .NET.

## What the rule cannot see

- A header compared in place, as in `req.headers['x-signature'] !== computed`, and short names such as `sig === expected`.
- A comparison with the expected value first. With the operators, `strcmp(`, `bytes.Equal(` and `SequenceEqual(`, the signature-like name has to come first: `expected !== signature`, `strcmp($expected, $signature)` and `bytes.Equal(expected, sig)` are not matched. `.equals(` is matched either way round for a name that contains signature, hmac, digest or checksum. A name that only says `hash` or `sig` is matched only as the argument, and only if it is `sig` or ends in `hash`: `expected.equals(storedHash)` is matched, `hash.equals(expected)` and `expected.equals(hashValue)` are not. `hash === stored`, where the right side has no telling name, is missed too.
- A route that never checks a signature at all. Compare the webhook and callback routes with the hits.

## References

- [Node.js crypto: timingSafeEqual](https://nodejs.org/api/crypto.html)
- [Python hmac: compare_digest](https://docs.python.org/3/library/hmac.html)
- [Go crypto/hmac: Equal](https://pkg.go.dev/crypto/hmac)
