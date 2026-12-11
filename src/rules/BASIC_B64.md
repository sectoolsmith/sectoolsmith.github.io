---
title: Is base64 encryption? toString('base64') in encrypt code
description: An encrypt function that only calls toString('base64') or btoa hides nothing. When such a hit is a finding, when it is harmless, and what to use instead.
languages: JavaScript, TypeScript
related: CRYPTO_FN, CIPHER_IV, CIPHER_ALGO, KDF, HARD_KEY
cwe: CWE-311, CWE-261
---

`BASIC_B64` finds lines where the word `encrypt` or `decrypt` is followed closely by base64 encoding or decoding: `toString('base64')`, `Buffer.from(..., 'base64')`, `btoa(` or `atob(`. Base64 is an encoding, not encryption: anyone can reverse it without a key.

The rule's kind is `weak`, but the same words also appear around real encryption, whose output is often base64-encoded for storage. The question for each hit is whether a cipher with a key runs anywhere between the input and the base64 step.

## When a hit is a finding

- **The function only encodes, and callers rely on it for confidentiality**: an `encrypt` helper used for tokens, personal data, API keys or values put in URLs and cookies.
- **Passwords are stored this way.** That is plain text with one more step. Passwords should not be encrypted at all, but hashed.

The line the rule was written for, and how little it hides:

```js
const encrypted = Buffer.from('EXAMPLE-api-token').toString('base64');
console.log(Buffer.from(encrypted, 'base64').toString('utf8')); // no key needed
```

## When it is harmless

- **Real encryption runs first**, and base64 only turns the ciphertext into text: `return encrypted.toString('base64')` after `createCipheriv`, or `const decrypted = decipher.update(Buffer.from(token, 'base64'))` before decrypting.
- Nobody relies on it for secrecy, such as a value that is only made URL-safe. Rename the function to `encode` / `decode` so the next reader does not trust it.
- Tests and fixtures.

## What to do instead

For data that must stay confidential, encrypt it with a key from a secret manager and an authenticated mode. In Node.js, `crypto.createCipheriv('aes-256-gcm', key, iv)` with a fresh `crypto.randomBytes(12)` IV per message, `getAuthTag()` on encrypt and `setAuthTag()` on decrypt. Base64 can still wrap the result.

For passwords, use Argon2id, scrypt or bcrypt through a maintained library, with cost parameters from the OWASP Password Storage Cheat Sheet.

Stored values change format, so plan a migration: read both for a period, write only the new one, then remove the old one. Values stored the old way were never protected. If they include secrets such as API keys or passwords, treat them as exposed and rotate them.

## What the rule cannot see

- **Encoding on another line.** `function encryptValue(t) {` followed by `return Buffer.from(t).toString('base64');` on the next line is not listed. `CRYPTO_FN` lists the function name, so read those helpers.
- **Other languages.** Python's `base64.b64encode` and PHP's `base64_encode` are not listed here, even inside a function called `encrypt`.
- **Other reversible tricks**, such as XOR of each character with a fixed number.

## References

- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [CWE-261: Weak Encoding for Password](https://cwe.mitre.org/data/definitions/261.html)
