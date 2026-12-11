---
title: Is crypto.createHash('sha1') secure? SHA-1 in Node.js
description: When crypto.createHash('sha1') is a finding now that SHA-1 collisions are practical, which uses a protocol fixes, such as WebSocket and git, and the fix.
languages: JavaScript, TypeScript
related: HASH_MD5, HMAC_WEAK, HASH_OTHER, HASH_NAME, SIG_ALG_WEAK, KDF
cwe: CWE-328, CWE-916
---

`HASH_SHA1` finds calls to `crypto.createHash('sha1')` and `createHash('sha-1')` in Node.js code. SHA-1 is fast, and collisions (two different inputs with the same hash) are practical. Ask of each hit: what does the code trust this value for?

## When a hit is a finding

- **It signs or checks something an attacker can influence**: a licence file, a download, a certificate. The first full SHA-1 collision was announced in February 2017, and a chosen-prefix collision, where the attacker picks the start of both inputs, followed. Its authors write that every attack practical on MD5 is now practical on SHA-1.
- **Passwords, PINs or security answers.** Speed is the problem here, not collisions: see `HASH_MD5`.
- **A token from guessable input or a home-made MAC**, such as a hash of an email address and `Date.now()`, or of a secret followed by the message. Report these as for `HASH_MD5`: SHA-256 would not fix them.

## When it is harmless

- **A protocol fixes the algorithm.** The WebSocket handshake computes `Sec-WebSocket-Accept` as a base64-encoded SHA-1 hash (RFC 6455), and git names objects by SHA-1. HOTP and TOTP codes are built on HMAC-SHA-1 (RFC 4226, RFC 6238) and usually show up under `HMAC_WEAK`. Check that the code does only what the protocol asks.
- **An identifier where nobody gains from a collision**: cache keys, ETags, content addressing. The published attacks find collisions, so the attacker must supply both inputs. Check uploads de-duplicated across users: one user can supply both.
- **A third party demands SHA-1.** Report it as forced and name the provider.
- Tests, fixtures and sample code that do not ship.

NIST has asked for SHA-1 to be phased out by 31 December 2030, so even harmless uses need a plan to retire them.

## What to do instead

For integrity checks, use SHA-256. When a key is involved, use HMAC-SHA-256:

```js
const crypto = require('node:crypto');

const digest = crypto.createHash('sha256').update(data).digest('hex');
const mac = crypto.createHmac('sha256', key).update(message).digest('hex');
```

For passwords, use Argon2id, scrypt or bcrypt with the parameters from the OWASP cheat sheet, never a plain hash, and re-hash each password at the next login. [Migrating password hashes](/weak-crypto-scan/migrate-password-hashes/) shows how to move stored SHA-1 hashes without a mass reset. For tokens, use `crypto.randomBytes`. A changed signature format needs a migration: accept both for a period, write only the new one, then remove the old.

## What the rule cannot see

- **Other spellings.** `createHash('SHA1')` in capitals and an algorithm passed in a variable are not matched. Both still appear under `HASH_OTHER`, and a literal `'sha1'` assigned elsewhere under `HASH_NAME`.
- **The one-shot API.** `crypto.hash('sha1', data)` is listed under `PHP_CRYPTO` instead, whose pattern for PHP's `hash()` matches it by accident. Spelled `'SHA1'` or `'sha-1'`, it fires no rule.
- **Signature algorithms.** `createHash('RSA-SHA1')` shows up under `SIG_ALG_WEAK`, and HMAC-SHA1 under `HMAC_WEAK`.

## References

- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
- [Stevens et al.: The first collision for full SHA-1](https://eprint.iacr.org/2017/190)
- [Leurent and Peyrin: SHA-1 is a Shambles](https://sha-mbles.github.io/)
- [NIST retires the SHA-1 cryptographic algorithm](https://www.nist.gov/news-events/news/2022/12/nist-retires-sha-1-cryptographic-algorithm)
- [RFC 6455: The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [RFC 4226: HOTP](https://www.rfc-editor.org/rfc/rfc4226.html)
- [RFC 6238: TOTP](https://www.rfc-editor.org/rfc/rfc6238.html)
- [Git: hash function transition](https://git-scm.com/docs/hash-function-transition)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
