---
title: Is my crypto.createCipheriv call safe? Four checks
description: How to review crypto.createCipheriv and createDecipheriv in Node.js: the algorithm, the key, the IV and the tag check, and when a call needs fixing.
languages: JavaScript, TypeScript
related: CIPHER_ALGO, STATIC_IV, ECB, KEY_LITERAL, HARD_KEY, CIPHER_NOIV, CRYPTO_FN
---

`CIPHER_IV` lists every call to `crypto.createCipheriv(` and `crypto.createDecipheriv(` in Node.js code. The rule's kind is `inventory`: a hit is not a problem in itself. It shows where data is encrypted and decrypted, so that you can read how well. The question for each hit is where the algorithm, the key and the IV come from, and whether tampering would be noticed.

## What to check

1. **The algorithm.** When it is a string literal, `CIPHER_ALGO` fires on the same line. DES, 3DES, RC4, Blowfish and any `-ecb` mode are findings. AES-CBC, CTR, CFB and OFB give no integrity. AES-GCM, AES-CCM and ChaCha20-Poly1305 are good choices.
2. **Where the key comes from**: configuration or a key service, or a literal in the source (then `KEY_LITERAL` or `HARD_KEY` usually fires too).
3. **Where the IV comes from.** It should be a fresh value from `crypto.randomBytes` for every message, stored next to the ciphertext. All zeros, a value from configuration or a slice of the key fires `STATIC_IV` when it is first assigned to a variable whose name starts with `iv` or `nonce`. Written straight into the call, as in `createCipheriv(algo, key, Buffer.alloc(16, 0))`, it fires no IV rule, so read the third argument of every hit. With GCM, two messages under the same key and nonce reveal the XOR of their plaintexts, and an attacker can forge tags.
4. **The tag is checked on decrypt.** With GCM and ChaCha20-Poly1305, `setAuthTag` must run before `final()`. With CCM it must run before `update()`, and CCM also needs `authTagLength`. Node.js then throws when the ciphertext or tag was changed. Set `authTagLength: 16` for GCM too, so that a cut-off tag is refused on every Node.js version. With CBC or CTR, look for a MAC over the IV and ciphertext, checked first. Without one the data is malleable, and CBC with distinguishable padding errors is a padding oracle.

```js
const crypto = require('node:crypto');

function decrypt(blob) {
  if (blob.length < 28) throw new Error('ciphertext too short'); // 12-byte IV + 16-byte tag
  const decipher = crypto.createDecipheriv('aes-256-gcm', key, blob.subarray(0, 12), { authTagLength: 16 });
  decipher.setAuthTag(blob.subarray(12, 28)); // final() throws if the data was changed
  return Buffer.concat([decipher.update(blob.subarray(28)), decipher.final()]).toString('utf8');
}
```

## What to do instead

Nothing, when all four checks pass. Otherwise move to AES-256-GCM with a random 12-byte IV per message and the tag verified, as above. That changes the stored format, so plan a migration: read both formats for a period, write only the new one, then remove the old one.

## What the rule cannot see

- **An algorithm passed as a variable.** `createCipheriv(algo, key, iv)` is listed, but `CIPHER_ALGO` only fires where the name is written as a string. Follow the variable.
- **An IV made once and reused.** `const iv = crypto.randomBytes(16)` at module level, shared by every call, fires no IV rule. Check that the IV is made inside the function that encrypts.
- **Other languages.** The rule is for Node.js only. A cipher name in quotes, as in PHP's `openssl_encrypt($data, 'aes-128-cbc', ...)`, shows up under `CIPHER_ALGO`, and some legacy forms under the per-language rules, but Java's `Cipher.getInstance("AES/CBC/PKCS5Padding")` and Python's `modes.CBC(iv)` fire no rule at all. Search for those by hand.

## References

- [Node.js crypto.createCipheriv](https://nodejs.org/api/crypto.html#cryptocreatecipherivalgorithm-key-iv-options)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
