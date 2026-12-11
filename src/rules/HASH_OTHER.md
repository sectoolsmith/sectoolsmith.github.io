---
title: Is crypto.createHash('sha256') safe for passwords?
description: crypto.createHash('sha256') on a password fires no weak-hash rule. What to check at every createHash and createHmac call in Node.js, and the scrypt fix.
languages: JavaScript, TypeScript
related: KDF, HASH_MD5, HASH_SHA1, HMAC_WEAK, KEY_LITERAL, SIG_COMPARE, DATE_TOKEN
cwe: CWE-916
---

`HASH_OTHER` lists every call to `crypto.createHash(` and `crypto.createHmac(`, whatever the algorithm. The rule's kind is `inventory`: a hit is not a problem in itself. It is there so that you can see what the strong hashes are used for, because a good algorithm in the wrong place gives no warning: `crypto.createHash('sha256')` on a password is one. The question for each hit is what the hash protects.

## What to check

- **A password, PIN or security answer goes in.** `createHash('sha256')` or `sha512` on a password fires none of the weak-hash rules and is still a High finding. A fast hash can be tried billions of times a second, salted or not.
- **A token comes out.** A hash of an email address, a user ID or the current time is a predictable token, whatever the algorithm. `DATE_TOKEN` often fires on the same line.
- **A home-made MAC.** A hash over a secret joined to a message, instead of `createHmac`. Rate it by what a forged message would do.
- **For `createHmac`, the key.** A literal in the source shows up under `KEY_LITERAL`. Then check how the result is compared (`SIG_COMPARE`) and whether a request with no signature is turned away.
- **Weak algorithms.** `md5` and `sha1` hits also appear under `HASH_MD5`, `HASH_SHA1` and `HMAC_WEAK`. Capitals (`'SHA1'`) and algorithms in a variable appear only here.

## When there are many hits

Leave out the weak ones, which other rules already report, and pull the hits near password words first:

```bash
awk -F'\t' '$2 == "HASH_OTHER"' hits.tsv | grep -vE "create(Hash|Hmac)\(\s*['\"\`](md5|sha-?1)['\"\`]" | grep -iE 'passw|pwd|\bpin\b|secret|otp|answer'
```

The first filter is case sensitive on purpose: `'SHA1'` and `'MD5'` in capitals are reported only here, so they stay in.

Hashes over file contents, request bodies for caching, and ETags are usually harmless.

## What to do instead

For passwords, use a slow, salted password hash with the parameters from the OWASP cheat sheet. With Node's built-in scrypt:

```js
const crypto = require('node:crypto');
const PARAMS = { N: 2 ** 17, r: 8, p: 1, maxmem: 1024 ** 3 }; // maxmem is the ceiling: raise it with the cost

function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const hash = crypto.scryptSync(password, salt, 32, PARAMS);
  return `scrypt$${PARAMS.N},${PARAMS.r},${PARAMS.p}$${salt.toString('base64')}$${hash.toString('base64')}`;
}
function checkPassword(password, stored) {
  const [, cost, salt, hash] = stored.split('$');
  const [N, r, p] = cost.split(',').map(Number);
  const actual = crypto.scryptSync(password, Buffer.from(salt, 'base64'), 32, { N, r, p, maxmem: PARAMS.maxmem });
  return crypto.timingSafeEqual(actual, Buffer.from(hash, 'base64'));
}
```

In a request handler, use the asynchronous `crypto.scrypt` so that the event loop is not blocked. Existing hashes need a migration: verify with the old scheme, re-hash on the next login, and store only the new one. The stored string carries its cost parameters, so they can be raised later. [Migrating password hashes](/weak-crypto-scan/migrate-password-hashes/) covers moving MD5 or SHA-1 hashes without a mass reset. For tokens, use `crypto.randomBytes`.

## What the rule cannot see

It does not see the one-shot `crypto.hash(` or WebCrypto's `crypto.subtle.digest(`, so a password hashed through either is not listed here.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
- [CWE-916: Use of Password Hash With Insufficient Computational Effort](https://cwe.mitre.org/data/definitions/916.html)
