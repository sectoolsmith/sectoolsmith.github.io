---
title: crypto.createCipher in Node.js: why it was removed
description: crypto.createCipher and createDecipher derive the key and a fixed IV from a password with MD5. When a hit matters, and how to move to createCipheriv.
languages: JavaScript, TypeScript
related: CIPHER_IV, CIPHER_ALGO, STATIC_IV, KEY_LITERAL, ECB, CRYPTOJS_AES
cwe: CWE-327, CWE-1204
---

`CIPHER_NOIV` finds calls to `crypto.createCipher(` and `crypto.createDecipher(` in Node.js code. Both take a password instead of a key, turn it into a key with one round of MD5 and no salt, and use no random IV, so the same password and the same plaintext always give the same ciphertext. Node.js deprecated them for years and removed them in Node.js 22. The rule's kind is `weak`. The question for each hit is what the ciphertext protects, and whether data encrypted this way must still be read.

## When a hit is a finding

- **It protects anything**: stored fields, cookies, tokens, values in URLs, files. A guessable password becomes a guessable key, and equal plaintexts are visible as equal ciphertexts.
- **The code still has to run.** On a current Node.js release the call no longer exists, and the line fails with `TypeError: crypto.createCipher is not a function`. That makes it a reliability risk on upgrade as well as a security one.

## When it is harmless

- Tests, fixtures and sample code that do not ship.
- Migration code whose only job is to read old ciphertext once and write it again with a modern scheme.

## What to do instead

Use `crypto.createCipheriv` with AES-256-GCM, a 32-byte key loaded from the environment or a secret manager, and a fresh random IV for every message. Store the IV and the authentication tag next to the ciphertext, and verify the tag on decrypt:

```js
const crypto = require('node:crypto');
const key = Buffer.from(process.env.DATA_KEY_HEX, 'hex'); // 32 bytes from a secret manager
function encrypt(plaintext) {
  const iv = crypto.randomBytes(12); // fresh for every message
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const ct = Buffer.concat([cipher.update(plaintext, 'utf8'), cipher.final()]);
  return Buffer.concat([iv, cipher.getAuthTag(), ct]); // store IV and tag with the ciphertext
}
function decrypt(blob) {
  if (blob.length < 28) throw new Error('ciphertext too short'); // 12-byte IV + 16-byte tag
  const decipher = crypto.createDecipheriv('aes-256-gcm', key, blob.subarray(0, 12), { authTagLength: 16 });
  decipher.setAuthTag(blob.subarray(12, 28)); // final() throws if the data was changed
  return Buffer.concat([decipher.update(blob.subarray(28)), decipher.final()]).toString('utf8');
}
```

Set `authTagLength: 16` so that a cut-off tag is refused on every Node.js version. The new lines still show up under `CIPHER_IV` and `CIPHER_ALGO`, which list every cipher call and name. That is expected.

If the code only has a password, the Node.js documentation recommends deriving the key with `crypto.scrypt()` or `crypto.pbkdf2()` and a random salt.

Stored ciphertext changes format, so plan a migration: read with both schemes for a period, write only the new one, then remove the old one. Re-encrypting before the upgrade is simplest. After it the old data can still be read: derive the key and IV from the password with MD5 the way `createDecipher` did (OpenSSL's `EVP_BytesToKey`, one round, no salt) and pass them to `createDecipheriv`.

## What the rule cannot see

The pattern matches the name `createCipher(` wherever it appears. node-forge has a call with the same name, `forge.cipher.createCipher('AES-CBC', key)`, which takes a real key and gets its IV from `cipher.start({ iv })`. It is listed too, and should be judged like `CIPHER_IV` and `CIPHER_ALGO`: check the mode and where the key and IV come from.

## References

- [Node.js deprecations: DEP0106](https://nodejs.org/api/deprecations.html#dep0106-cryptocreatecipher-and-cryptocreatedecipher)
- [Node.js crypto.createCipheriv](https://nodejs.org/api/crypto.html#cryptocreatecipherivalgorithm-key-iv-options)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
