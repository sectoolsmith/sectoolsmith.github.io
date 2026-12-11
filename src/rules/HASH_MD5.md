---
title: Is crypto.createHash('md5') secure? MD5 in Node.js
description: When crypto.createHash('md5') in Node.js is a security finding and when it is harmless: passwords, signatures and tokens versus cache keys, and the fix.
languages: JavaScript, TypeScript
related: HASH_SHA1, HMAC_WEAK, MD5_CALL, HASH_NAME, HASH_OTHER, KDF
cwe: CWE-328, CWE-916
---

`HASH_MD5` finds every call to `crypto.createHash('md5')` in Node.js code. MD5 is fast to compute, and collisions (two different inputs with the same hash) are practical. Whether that matters depends on what the hash protects, so read each hit with one question in mind: what does the code trust this value for?

## When a hit is a finding

- **Passwords, PINs or security answers are hashed with it.** A fast hash can be tried billions of times a second, and a salt does not change that.
- **It signs or checks something an attacker can influence**: a document, a licence file, a download, a firmware image.
- **It makes a token from guessable input**, such as `md5(email + timestamp)` for a password reset. The weakness is the predictable input, so report it as a predictable token. A stronger hash would not fix it.
- **It is a home-made MAC**, such as `md5(secret + message)`. A message signed that way can be extended by someone who does not know the secret.

## When it is harmless

- Cache keys, ETags, file de-duplication, sharding and Gravatar URLs, where nobody gains from a collision.
- A third party's API demands an MD5 signature. Report it as forced by a third party and name the provider. Then check that the team has not added a weak comparison or a hardcoded key of its own.
- Tests, fixtures and sample code that do not ship.

De-duplication stops being harmless when one user's upload can stand in for another's: then a collision gains something.

## What to do instead

For integrity checks and signatures, use SHA-256, and HMAC-SHA-256 when a key is involved:

```js
const crypto = require('node:crypto');

const digest = crypto.createHash('sha256').update(data).digest('hex');
const mac = crypto.createHmac('sha256', key).update(message).digest('hex');
```

For passwords, no plain hash is right, SHA-256 included. Use Argon2id, scrypt or bcrypt through a maintained library, and re-hash each user's password at the next login. [Migrating password hashes](/weak-crypto-scan/migrate-password-hashes/) shows how to move stored MD5 hashes without a mass reset. For tokens, take the value from `crypto.randomBytes`, and do not derive it from anything.

## What the rule cannot see

It matches the literal call in lower case. `createHash('MD5')` in capitals and an algorithm passed in a variable are not matched, but both still appear under `HASH_OTHER`. The one-shot `crypto.hash('md5', data)` is not matched either: it is listed under `PHP_CRYPTO`, whose pattern for PHP's `hash()` matches it by accident, and spelled `crypto.hash('MD5', data)` it fires no rule at all. MD5 from a helper library shows up under `MD5_LIB` and `MD5_CALL`, and an algorithm name passed as a value under `HASH_NAME`. A password hashed with `createHash('sha256')` fires none of the weak-hash rules, which is why `HASH_OTHER` lists every `createHash` call.

## References

- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [CWE-328: Use of Weak Hash](https://cwe.mitre.org/data/definitions/328.html)
