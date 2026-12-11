---
title: crypto.createSign and crypto.sign in Node.js: what to check
description: crypto.createSign, createVerify, crypto.sign and crypto.verify in Node.js: when a signing call is weak, when it is fine, and a working example.
languages: JavaScript, TypeScript
related: SIG_ALG_WEAK, SIG_COMPARE, KEY_SIZE, RSA, PRIVKEY, HASH_NAME
cwe: CWE-327
---

`SIGN` lists the calls that create or check a digital signature with Node's `crypto` module: `createSign(`, `createVerify(`, `crypto.sign(` and `crypto.verify(`. The rule's kind is `inventory`, so a hit is not a problem in itself. It shows where signatures happen, so that you can read how they are made. The same list is part of a post-quantum inventory, since RSA and elliptic-curve signatures are what a large quantum computer would break. That is planning input, not a finding today.

## What to check

1. **The digest.** A name with `sha1` or `md5` in it, such as `createSign('RSA-SHA1')`, is a legacy signature: `SIG_ALG_WEAK` judges those. A bare `'sha1'` is flagged only by `HASH_NAME`, so read the argument at every hit. Node's documentation advises digest names (`'sha256'`) over signature names (`'RSA-SHA256'`), because the latter do not work for every algorithm.
2. **The key.** RSA or DSA below 2048 bits is a finding (`KEY_SIZE`). Find where the private key comes from: a secret manager, a file in the repository (`PRIVKEY`) or a literal.
3. **The padding.** For RSA signatures, PKCS#1 v1.5 is still acceptable and PSS is preferred for new work.
4. **For a verify, the result is used.** Check that the code rejects when the signature is missing or does not verify, and that it verifies the bytes that were signed, such as the raw request body and not a re-serialised object.

```js
const crypto = require('node:crypto');
const data = Buffer.from('order:1234:paid');
const { privateKey: rsaPrivate, publicKey: rsaPublic } = crypto.generateKeyPairSync('rsa', { modulusLength: 3072 });
const { privateKey: edPrivate, publicKey: edPublic } = crypto.generateKeyPairSync('ed25519');

// RSA or ECDSA: name the digest
const rsaSig = crypto.sign('sha256', data, rsaPrivate);
crypto.verify('sha256', data, rsaPublic, rsaSig); // true

// Ed25519: the algorithm must be null
const edSig = crypto.sign(null, data, edPrivate);
crypto.verify(null, data, edPublic, edSig); // true
```

Key generation with `generateKeyPairSync` fires `RSA` too, whatever the key type, so the Ed25519 key above shows up there as well.

## What the rule cannot see

- WebCrypto's `crypto.subtle.sign` and `crypto.subtle.verify`, and `sign(` or `verify(` imported by name from `node:crypto`.
- Other languages: Java's `Signature.getInstance`, PHP's `openssl_sign`, signing in Python's `cryptography`. `SIG_ALG_WEAK` still finds some weak names there, such as Java's `SHA1withRSA`, but not PHP's `OPENSSL_ALGO_SHA1`.

## References

- [Node.js crypto module](https://nodejs.org/api/crypto.html)
