---
title: privateEncrypt, RSA_PKCS1_PADDING and modp groups in Node.js
description: privateEncrypt, publicEncrypt, RSA_PKCS1_PADDING and Diffie-Hellman groups in Node.js: which padding, group or curve is a finding, and the OAEP and PSS fix.
languages: JavaScript, TypeScript
related: KEY_SIZE, SIGN, SIG_ALG_WEAK, JWT_ALG, TLS_OLD, PRIVKEY
cwe: CWE-780, CWE-327
---

`RSA` finds public-key code in Node.js: the padding constants `RSA_PKCS1_PADDING`, `RSA_NO_PADDING` and `RSA_PKCS1_OAEP_PADDING`, the calls `publicEncrypt`, `privateDecrypt`, `privateEncrypt` and `publicDecrypt`, the `node-rsa` package, `modulusLength`, `generateKeyPair`, `namedCurve`, and Diffie-Hellman through `createDiffieHellman`, `getDiffieHellman`, `createECDH` and `'modp'` group names. Most of these are fine, which is why the rule's kind is `review`. The questions for each hit are which padding, which group or curve, and how large the key is.

## When a hit is a finding

- **`RSA_PKCS1_PADDING` for encryption**, where an attacker can submit ciphertexts and observe errors. That is exposed to Bleichenbacher-style attacks; prefer OAEP. Current Node.js answers a bad PKCS#1 v1.5 ciphertext with random bytes instead of an error, which removes the plainest signal, but OAEP remains the right choice and other runtimes may still leak. For signatures, PKCS#1 v1.5 is still acceptable and PSS is preferred for new work.
- **`RSA_NO_PADDING`** wherever it encrypts or signs application data.
- **`privateEncrypt` / `publicDecrypt` used as a home-made signature.** Replace them with a real signature API.
- **The Diffie-Hellman groups `modp1`, `modp2` and `modp5`.** They are too small. The Node.js documentation lists them as 768, 1024 and 1536 bits and as deprecated.
- **A curve below 224 bits, or an unusual curve.** `KEY_SIZE` also fires on the small ones.

## When it is harmless

- `publicEncrypt` and `privateDecrypt` with no `padding` option, which default to OAEP in Node.js.
- Key generation with RSA of 2048 bits or more, or with P-256, P-384, X25519 or Ed25519. `prime256v1` is another name for P-256.
- Tests and fixtures.

These hits still matter for planning. A large enough quantum computer would break RSA, Diffie-Hellman and elliptic curves, so they form the inventory for a post-quantum migration. They are planning input, not vulnerabilities.

## What to do instead

Use OAEP to encrypt and a signature API to sign, with keys of 3072 bits or more for keys meant to last:

```js
const crypto = require('node:crypto');
const { publicKey, privateKey } = crypto.generateKeyPairSync('rsa', { modulusLength: 3072 });
const oaep = { padding: crypto.constants.RSA_PKCS1_OAEP_PADDING, oaepHash: 'sha256' };
const ct = crypto.publicEncrypt({ key: publicKey, ...oaep }, data);
const pt = crypto.privateDecrypt({ key: privateKey, ...oaep }, ct);
// A signature, instead of privateEncrypt / publicDecrypt:
const pss = { padding: crypto.constants.RSA_PKCS1_PSS_PADDING };
const sig = crypto.sign('sha256', data, { key: privateKey, ...pss });
const ok = crypto.verify('sha256', data, { key: publicKey, ...pss }, sig);
```

For Diffie-Hellman, use `'modp14'` or larger, or ECDH on P-256 or X25519. A new padding or signature format changes the wire format, so both sides must move together: accept both for a period, send only the new one, then remove the old one.

## What the rule cannot see

The rule is written for Node.js, but some of its words occur elsewhere: `'modp'` group names in any language, `generateKeyPair()` in Java and Kotlin, and `modulusLength` or `namedCurve` in WebCrypto. Python's `padding.PKCS1v15()`, Java's `KeyPairGenerator.getInstance("RSA")` and PHP's `openssl_public_encrypt(..., OPENSSL_PKCS1_PADDING)` fire no rule; small key sizes in those languages show up under `KEY_SIZE`. A `modulusLength` set from a constant is listed here, but its size is not checked.

## References

- [Node.js crypto module](https://nodejs.org/api/crypto.html)
- [Node.js crypto.privateDecrypt](https://nodejs.org/api/crypto.html#cryptoprivatedecryptprivatekey-buffer)
- [OpenSSL: EVP_PKEY_CTX_ctrl, RSA padding modes](https://docs.openssl.org/master/man3/EVP_PKEY_CTX_ctrl/)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- [CWE-780: Use of RSA Algorithm without OAEP](https://cwe.mitre.org/data/definitions/780.html)
