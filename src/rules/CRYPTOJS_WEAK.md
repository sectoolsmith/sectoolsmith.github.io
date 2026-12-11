---
title: CryptoJS.MD5, SHA1, DES and RC4: replacing crypto-js
description: CryptoJS.MD5, CryptoJS.SHA1, TripleDES, RC4 and Rabbit in crypto-js, a library no longer maintained: when a hit is a finding, and what to use instead.
languages: JavaScript, TypeScript
related: CRYPTOJS_AES, HASH_MD5, CIPHER_ALGO, KEY_LITERAL, MD5_CALL, MD5_LIB
cwe: CWE-327, CWE-328
---

`CRYPTOJS_WEAK` finds the legacy algorithms of the `crypto-js` library: `CryptoJS.MD5`, `CryptoJS.SHA1`, `CryptoJS.HmacMD5`, `CryptoJS.HmacSHA1`, `CryptoJS.DES`, `CryptoJS.TripleDES`, `CryptoJS.RC4`, `CryptoJS.Rabbit` and their variants, and imports such as `crypto-js/md5` or `crypto-js/tripledes`. The rule's kind is `weak`. The library's own README says it is no longer maintained, so every hit is also a dependency to retire. For each hit, ask what the hash or the ciphertext protects.

## When a hit is a finding

- **MD5 or SHA1 on passwords, PINs or security answers.** A fast hash can be tried billions of times a second, and a salt does not change that.
- **MD5 or SHA1 for signatures, integrity checks over input an attacker picks, or tokens** made from guessable input. Report a hashed email or timestamp as a predictable token: a stronger hash would not fix it.
- **DES, TripleDES, RC4 or Rabbit protecting data.** DES, TripleDES and RC4 are legacy ciphers, and none of these calls checks integrity, so ask what happens if an attacker changes the ciphertext.
- **Encryption in browser code.** A key that ships to the browser protects nothing from the user who holds it. A literal key also fires `KEY_LITERAL`.

`HmacMD5` and `HmacSHA1` are milder: HMAC does not rely on collision resistance. Rate them Low unless the key is also weak. Both also fire `SIG_ALG_WEAK`: report each call once.

## When it is harmless

- MD5 or SHA1 as a cache key, ETag or change check, where nobody gains from a collision.
- An algorithm a third party dictates. Report it as forced by a third party and name the provider.
- Tests and examples that do not ship.

## What to do instead

Use the platform's own crypto. For hashes, `crypto.createHash('sha256')` in Node.js and `crypto.subtle.digest('SHA-256', data)` in a browser. For encryption, AES-256-GCM with a fresh random IV for each message:

```js
const crypto = require('node:crypto');
const key = Buffer.from(process.env.DATA_KEY, 'base64'); // 32 bytes
function encrypt(plaintext) {
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const data = Buffer.concat([cipher.update(plaintext, 'utf8'), cipher.final()]);
  return Buffer.concat([iv, cipher.getAuthTag(), data]).toString('base64');
}
function decrypt(blob) {
  const buf = Buffer.from(blob, 'base64');
  const decipher = crypto.createDecipheriv('aes-256-gcm', key, buf.subarray(0, 12), { authTagLength: 16 });
  decipher.setAuthTag(buf.subarray(12, 28));
  return Buffer.concat([decipher.update(buf.subarray(28)), decipher.final()]).toString('utf8');
}
```

Pass `authTagLength: 16` when you decrypt: Node.js releases before v26 accept a shorter tag, and a short tag is easy to forge. The new code is still listed under `CIPHER_ALGO`, `CIPHER_IV` and `CRYPTO_FN`, and its IV line under `CSPRNG_GOOD`. That is expected: those rules list cipher calls, helpers named `encrypt` or `decrypt`, and secure random calls. Records encrypted the old way need a migration: decrypt with the old scheme on read, write only the new format, then remove the old code.

## What the rule cannot see

- `import { MD5 } from 'crypto-js'` followed by `MD5(text)`: the call fires `MD5_CALL` instead.
- `CryptoJS.algo.SHA1.create()` and other routes through `CryptoJS.algo`.
- `CryptoJS.AES` with a passphrase, which is under `CRYPTOJS_AES`.

## References

- [crypto-js README](https://github.com/brix/crypto-js)
- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
- [Node.js deprecations: DEP0182](https://nodejs.org/api/deprecations.html#dep0182-short-gcm-authentication-tags-without-explicit-authtaglength)
- [MDN: SubtleCrypto.digest()](https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/digest)
