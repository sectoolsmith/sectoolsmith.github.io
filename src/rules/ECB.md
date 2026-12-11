---
title: aes-128-ecb and AES.MODE_ECB: why ECB mode leaks data
description: Why 'aes-128-ecb', AES.MODE_ECB and CryptoJS.mode.ECB show which blocks of data are equal, the rare harmless use of ECB, and how to move to AES-GCM.
languages: JavaScript, TypeScript, Python, PHP, Ruby, Shell
related: CIPHER_ALGO, CIPHER_IV, CRYPTOJS_AES, JAVA_DOTNET_CRYPTO, SQL_CRYPTO, STATIC_IV
cwe: CWE-327
---

`ECB` finds block-cipher encryption in Electronic Codebook mode: cipher names such as `'aes-128-ecb'` or `-des-ecb`, Python's `AES.MODE_ECB` and CryptoJS's `CryptoJS.mode.ECB`. ECB encrypts every block on its own with the same key, so identical plaintext blocks give identical ciphertext blocks, and anyone who sees the ciphertext sees the structure of the data. The rule's kind is `weak`. The question for each hit is what the ciphertext protects.

## When a hit is a finding

- **It encrypts data of any size or structure**: records, IDs, tokens, cookies, files. Equal values encrypt to equal ciphertexts, so an observer can tell which records match, and blocks can be cut and pasted between messages without the key.
- **ECB gives no integrity at all.** Nothing notices a changed or reordered block.

Two equal 16-byte blocks of plaintext, encrypted in ECB:

```js
const crypto = require('node:crypto');
const key = crypto.randomBytes(16);
const c = crypto.createCipheriv('aes-128-ecb', key, null);
const ct = Buffer.concat([c.update('A'.repeat(32)), c.final()]);
console.log(ct.subarray(0, 16).equals(ct.subarray(16, 32))); // true: equal blocks show
```

## When it is harmless

- Encrypting a single random block as one step inside a vetted construction, such as a key-wrap step. That is the rare legitimate use.
- Tests, fixtures, and names in deny-lists or migration code that exists to move away from ECB.
- A name that is not a cipher mode at all, such as `exchange_rate_source_ecb`. The pattern matches any word ending in `-ecb` or `_ecb`.

## What to do instead

Use an authenticated mode with a fresh random nonce for every message, stored next to the ciphertext. In Node.js:

```js
const crypto = require('node:crypto');
const key = Buffer.from(process.env.DATA_KEY_HEX, 'hex'); // 32 bytes from a secret manager
function encrypt(plaintext) {
  const iv = crypto.randomBytes(12); // fresh for every message
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const ct = Buffer.concat([cipher.update(plaintext, 'utf8'), cipher.final()]);
  return Buffer.concat([iv, cipher.getAuthTag(), ct]); // decrypt checks the tag with setAuthTag
}
```

The new line still shows up under `CIPHER_IV` and `CIPHER_ALGO`, which list every cipher call and name. That is expected.

In Python, use `AESGCM` from the `cryptography` package with a nonce from `os.urandom(12)`. In PHP, `openssl_encrypt` with `'aes-256-gcm'` and its `$tag` argument. On decrypt, check first that the tag is 16 bytes long, because `openssl_decrypt` does not check its length.

Every stored value changes, so plan a migration: read both formats for a period, write only the new one, then remove the old one.

## What the rule cannot see

- Java's `Cipher.getInstance("AES/ECB/PKCS5Padding")`, plain `Cipher.getInstance("AES")` (ECB with the default provider) and .NET's `CipherMode.ECB` are listed under `JAVA_DOTNET_CRYPTO`, not here.
- MySQL's `AES_ENCRYPT` uses ECB unless `block_encryption_mode` is changed. It shows up under `SQL_CRYPTO`.
- Python's `cryptography` package written as `modes.ECB()` fires no rule.

## References

- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- [cryptography: authenticated encryption](https://cryptography.io/en/latest/hazmat/primitives/aead/)
- [Node.js crypto.createCipheriv](https://nodejs.org/api/crypto.html#cryptocreatecipherivalgorithm-key-iv-options)
- [PHP openssl_decrypt](https://www.php.net/manual/en/function.openssl-decrypt.php)
