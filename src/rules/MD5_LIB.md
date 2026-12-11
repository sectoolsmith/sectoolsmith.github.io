---
title: require('md5'), object-hash and other JS hash packages
description: require('md5'), sha1, object-hash and js-sha256 in JavaScript: how to follow the import to its calls, when the hash is a finding, and the node:crypto fix.
languages: JavaScript, TypeScript
related: MD5_CALL, HASH_MD5, HASH_NAME, CRYPTOJS_WEAK, HASH_OTHER, KDF
cwe: CWE-328
---

`MD5_LIB` finds `require(...)` and `import ... from` lines, such as `require('md5')`, for standalone hash packages: `md5`, `js-md5`, `blueimp-md5`, `md5-hex`, `md5-file`, `crypto-md5`, `sha1`, `js-sha1`, `object-hash`, `hash.js`, `sha.js` and `js-sha256`. The rule's kind is `review`. An import says nothing about what is hashed, so follow it to the calls and judge those. The question is the same as for any hash: what does the code trust the value for?

## When a hit is a finding

- **The library hashes passwords, PINs or security answers.** A fast hash can be tried billions of times a second, and a salt does not change that. This holds for `js-sha256` too.
- **It signs or checks something an attacker can influence**, such as a download, a licence file or a document, with MD5 or SHA-1.
- **It builds a token from guessable input**, such as the hash of an email address and a timestamp. Report it as a predictable token: a stronger hash would not fix it.
- **It forms a home-made MAC**: the hash of a secret joined to a message.

## When it is harmless

- Cache keys, ETags, file de-duplication, Gravatar URLs and change detection, where nobody gains from a collision.
- `object-hash` used to compare or index objects. Its own documentation says the SHA-1 it uses by default is not considered secure, so check that the value is not used as a signature or a token.
- Tests and build scripts that do not ship.

## What to do instead

In Node.js, the built-in module covers what these packages do, with SHA-256:

```js
const { createHash } = require('node:crypto');

const etag = createHash('sha256').update(body).digest('hex');
```

In a browser, use `crypto.subtle.digest('SHA-256', bytes)`. For passwords, use Argon2id, scrypt or bcrypt through a maintained library, and re-hash at the next login. For tokens, use `crypto.randomBytes` or `crypto.getRandomValues`. When a stored hash format changes, accept both for a period, write only the new one, then remove the old.

## What the rule cannot see

- **The calls.** The rule matches the import line only. A bare `md5(` or `sha1(` call fires `MD5_CALL`, so the uses of `md5` and `sha1` usually show up there.
- **Other forms of import.** A dynamic `await import('md5')` does not fire this rule, though `HASH_NAME` picks up the quoted name. Packages outside the list, and a dependency entry in `package.json`, are not matched.
- **Duplicates.** `require('md5')` and `import sha1 from 'sha1'` also fire `HASH_NAME`.

## References

- [object-hash documentation](https://github.com/puleos/object-hash)
- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
- [MDN: SubtleCrypto.digest()](https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/digest)
