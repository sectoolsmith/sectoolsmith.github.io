---
title: Home-made encrypt() and hashPassword(): what to check
description: Functions named encrypt, decrypt, hashPassword or generateToken are where home-made crypto hides. What to check in each, and a vetted AES-GCM replacement.
languages: JavaScript, TypeScript, Python, PHP, Java, Kotlin, C#, Go, Ruby, Swift
related: CIPHER_IV, STATIC_IV, KEY_LITERAL, MATH_RANDOM, BASIC_B64, KDF, CSPRNG_GOOD
---

`CRYPTO_FN` lists the definitions of functions whose names suggest home-made crypto: `encrypt`, `decrypt`, `hashPassword`, `randomString`, `generateToken`, `generateOtp`, `generateResetToken`, `createAccessToken` and similar. It matches `function`, `def`, `func` and `fun` declarations, methods with modifiers such as `public` or `static`, class methods and arrow functions. The rule's kind is `inventory`: a hit is not a problem in itself, but it is the best place to start reading whole files.

## What to check

A typical helper combines several of the weaknesses that other rules find one line at a time: a literal key, a fixed IV, CBC without a MAC and `Math.random()` for the token. Read the whole function, report it once with all its problems, then list its callers to show what depends on it.

- **`encrypt` and `decrypt`**: the algorithm and mode, where the key comes from, whether the IV or nonce is fresh for every message, and whether the authentication tag is checked on decrypt. A function that only base64-encodes is `BASIC_B64`.
- **`hashPassword`**: a fast hash such as MD5 or SHA-256 is a finding. See `KDF` for the work factor of bcrypt, scrypt, Argon2 and PBKDF2.
- **`generateToken`, `generateOtp`, `randomString`**: the value must come from a CSPRNG, and short codes need an attempt limit and an expiry.

Also look for what is absent: an `encrypt` with no matching authenticity check, a `generateToken` with no expiry anywhere near it.

## What to do instead

Replace the helper with a vetted construction. In Node.js, AES-256-GCM with a random nonce per message and a 32-byte key from configuration, such as `Buffer.from(process.env.DATA_KEY, 'base64')`:

```js
const crypto = require('node:crypto');
function encrypt(key, plaintext) {
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const data = Buffer.concat([cipher.update(plaintext, 'utf8'), cipher.final()]);
  return Buffer.concat([iv, cipher.getAuthTag(), data]).toString('base64');
}
function decrypt(key, blob) {
  const buf = Buffer.from(blob, 'base64');
  if (buf.length < 28) throw new Error('ciphertext too short');
  const decipher = crypto.createDecipheriv('aes-256-gcm', key, buf.subarray(0, 12), { authTagLength: 16 });
  decipher.setAuthTag(buf.subarray(12, 28));
  return Buffer.concat([decipher.update(buf.subarray(28)), decipher.final()]).toString('utf8');
}
```

Pass `authTagLength: 16` when you decrypt. Node.js releases before v26 accept a shorter tag, and a short tag is easy to forge. This code fires `CRYPTO_FN`, `CIPHER_ALGO`, `CIPHER_IV` and `CSPRNG_GOOD` in its turn, and those hits are harmless.

A new format for stored ciphertext or tokens needs a migration: read both formats for a period, write only the new one, then remove the old.

## What the rule cannot see

- Calls. It lists where a helper is defined, not where it is used.
- Names outside its list, such as `makeToken`, `newSessionId`, `signPayload` or `randomToken`.
- It also lists harmless names that share a stem, such as `encryptionStatus` or `generateErrorCode`.

## References

- [Node.js crypto.createDecipheriv()](https://nodejs.org/api/crypto.html#cryptocreatedecipherivalgorithm-key-iv-options)
- [Node.js deprecations: DEP0182](https://nodejs.org/api/deprecations.html#dep0182-short-gcm-authentication-tags-without-explicit-authtaglength)
