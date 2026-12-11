---
title: Buffer.alloc(16, 0) as an IV: fixed and reused nonces
description: Is a zero IV such as Buffer.alloc(16, 0), an IV from config or one cut from the key a problem? When a fixed IV or nonce is a finding, and the fix.
languages: JavaScript, TypeScript, Python, Java, PHP, Ruby
related: CIPHER_IV, CIPHER_ALGO, KEY_LITERAL, HARD_KEY, ECB, CRYPTO_FN
cwe: CWE-1204, CWE-329, CWE-323
---

`STATIC_IV` finds an IV or nonce that looks the same for every message: `Buffer.alloc(16, 0)`, `new Uint8Array(12)`, `b'\x00' * 16`, `bytes(12)`, Java's `new IvParameterSpec(new byte[16])`, a value read from `process.env`, `config`, `os.environ`, `getenv` or `ENV[`, or a slice of the key such as `key.slice(0, 16)`. The rule's kind is `review`, because a buffer is often allocated first and filled with random bytes afterwards. The question for each hit is whether the same IV or nonce is ever used twice with the same key.

## When a hit is a finding

- **CBC with a fixed IV** is deterministic: the same plaintext gives the same ciphertext, and messages that start the same show it.
- **GCM or CTR with a repeated nonce** is far worse. Two messages under the same nonce reveal the XOR of their plaintexts, and with GCM an attacker can also forge authentication tags.
- **An IV cut from the key** repeats for every message, and IVs are usually stored or sent in the clear next to the ciphertext, so it can expose part of the key too.
- An IV from configuration is one value for every message, however carefully it was generated.

## When it is harmless

- The buffer is filled from a secure generator before use, for example `crypto.randomFillSync(iv)` on the next line.
- The nonce is not cryptographic, such as a Content-Security-Policy nonce taken from the request context.
- The name only starts with `iv` or `nonce`, such as `ivLength = config.ivLength`.
- Tests and fixtures.

## What to do instead

Make a new random IV or nonce for every message and store it next to the ciphertext. It does not have to be secret, only unique. In Node.js with AES-GCM:

```js
const crypto = require('node:crypto');
const key = Buffer.from(process.env.DATA_KEY_HEX, 'hex'); // 32 bytes from a secret manager
function encrypt(plaintext) {
  const iv = crypto.randomBytes(12); // fresh for every message
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const ct = Buffer.concat([cipher.update(plaintext, 'utf8'), cipher.final()]);
  return Buffer.concat([iv, cipher.getAuthTag(), ct]); // store IV and tag with the ciphertext
}
```

The new line still shows up under `CIPHER_IV` and `CIPHER_ALGO`, which list every cipher call and name. That is expected.

In Python, use `os.urandom(12)` as the nonce for `AESGCM` from the `cryptography` package. In Java, fill the IV array from `SecureRandom`.

Records written with the fixed IV need it to decrypt, so plan a migration: read both formats for a period (the old one with the fixed IV, the new one with the stored IV), write only the new one, then remove the old one.

## What the rule cannot see

- **An IV made once and reused.** `const iv = crypto.randomBytes(16)` at module level, shared by every call, fires no IV rule.
- **An IV written into the call.** `createCipheriv(algo, key, Buffer.alloc(16, 0))` or `createCipheriv(algo, key, key.slice(0, 16))` fires no IV rule, because only assignments to a name starting with `iv` or `nonce` are read. Check the third argument of every `CIPHER_IV` hit.
- **A literal IV** such as `Buffer.from('...')` is not listed here; `HARD_KEY` may catch it.
- **Other forms**: Go's `make([]byte, 16)`, C#'s `aes.IV = new byte[16]`, Kotlin's `IvParameterSpec(ByteArray(16))` and PHP's `substr($key, 0, 16)` fire no rule.

## References

- [MDN: AesGcmParams](https://developer.mozilla.org/en-US/docs/Web/API/AesGcmParams)
- [cryptography: authenticated encryption](https://cryptography.io/en/latest/hazmat/primitives/aead/)
- [Node.js crypto.createCipheriv](https://nodejs.org/api/crypto.html#cryptocreatecipherivalgorithm-key-iv-options)
