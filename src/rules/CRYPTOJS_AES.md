---
title: Is CryptoJS.AES.encrypt secure? Passphrases and keys
description: When CryptoJS.AES.encrypt with a passphrase or a key shipped to the browser is a finding, why its default CBC mode checks nothing, and the Web Crypto fix.
languages: JavaScript, TypeScript
related: CRYPTOJS_WEAK, ECB, CIPHER_ALGO, KEY_LITERAL, HARD_KEY, KDF, CIPHER_IV
cwe: CWE-327, CWE-321
---

`CRYPTOJS_AES` finds code that uses the `crypto-js` package for encryption: `CryptoJS.AES.encrypt(` and `decrypt(`, imports of `crypto-js/aes`, and the helpers `CryptoJS.mode`, `CryptoJS.pad`, `CryptoJS.enc`, `CryptoJS.PBKDF2` and `CryptoJS.lib`. AES itself is fine, so the rule's kind is `review`. Three things decide a hit: what the key is, where the code runs, and whether anything checks the ciphertext.

## When a hit is a finding

- **The key is a string.** `CryptoJS.AES.encrypt(text, "passphrase")` treats the string as a passphrase and turns it into a key with an MD5-based derivation of one iteration. A guessable passphrase gives a guessable key.
- **The code runs in a browser or a mobile app and the key ships with it.** Whoever holds the bundle holds the key, so the encryption protects nothing from that user. Ask what it is for: hiding a value from the user, "encrypting" a request body, or storing data locally.
- **The key is a literal** in the source. `KEY_LITERAL` or `HARD_KEY` usually fires on the same line.
- **`CryptoJS.mode.ECB`** is used. `ECB` fires too.
- **`CryptoJS.PBKDF2` runs on its defaults.** Without `hasher` and `iterations`, releases before 4.2.0 use SHA-1 and a single iteration. Read the installed version in the lock file, and set both options in the code.
- **No MAC.** `CryptoJS.AES` uses CBC by default and checks nothing on decrypt, so the data can be changed without the key. Judge it like CBC under `CIPHER_ALGO`: usually Medium, and High when the ciphertext comes back from an untrusted party, such as a cookie, a URL parameter or a token.

## When it is harmless

- The hit is a helper such as `CryptoJS.enc.Hex` in code that only hashes. The pattern matches every `CryptoJS.enc` use; a weak hash there shows up under `CRYPTOJS_WEAK`.
- Tests, fixtures and sample code that do not ship.

## What to do instead

The `crypto-js` README says the library is no longer maintained and points to the native `crypto` module. In a browser, use Web Crypto with AES-GCM and a new random IV for every message; `decrypt` rejects data that was changed:

```js
const key = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
const iv = crypto.getRandomValues(new Uint8Array(12)); // new IV for every message
const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(text));
const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv }, key, ct);
```

On a server, use `crypto.createCipheriv('aes-256-gcm', key, iv)` with a key from a secret manager. When the key has to come from a password, derive it with PBKDF2, scrypt or Argon2id and a random salt, and take the cost parameters from the OWASP Password Storage Cheat Sheet. When the key would ship to the browser anyway, move the work to the server or drop the encryption.

Stored ciphertext changes format, so plan a migration: read both for a period, write only the new one, then remove the old one.

## What the rule cannot see

A named import, `import { AES } from 'crypto-js'` followed by `AES.encrypt(...)`, is not listed, and neither is the package under another variable name. Search for `crypto-js` in the imports to find those.

## References

- [crypto-js README](https://github.com/brix/crypto-js), with the release notes of 4.2.0
- [crypto-js 4.1.1, pbkdf2.js: the old defaults](https://github.com/brix/crypto-js/blob/4.1.1/pbkdf2.js)
- [MDN: AesGcmParams](https://developer.mozilla.org/en-US/docs/Web/API/AesGcmParams)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
