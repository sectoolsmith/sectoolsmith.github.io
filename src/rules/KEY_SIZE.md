---
title: Is a 1024-bit RSA key still safe? Small keys and curves
description: modulusLength: 1024, openssl genrsa 1024, ssh-keygen -b 1024 and curves under 224 bits: when a small key is a finding, and what size to use instead.
languages: JavaScript, TypeScript, Python, Java, Kotlin, C#, Go, PHP, Ruby, Shell, Config files
related: RSA, SIGN, OPENSSL_CLI, TLS_OLD, SSH_ALGO, PRIVKEY
cwe: CWE-326
---

`KEY_SIZE` finds a public-key size below 2048 bits or a named elliptic curve below 224 bits: `modulusLength: 1024`, `key_size=1024`, `'private_key_bits' => 1024`, `rsa.GenerateKey(rand.Reader, 1024)`, `kpg.initialize(1024)`, `new RSACryptoServiceProvider(1024)`, `OpenSSL::PKey::RSA.new(1024)`, `openssl genrsa ... 1024`, `openssl dhparam ... 1536`, `ssh-keygen -b 1024`, and curves such as `secp160r1`, `secp192r1`, `prime192v1`, `P-192`, `sect163*` and `brainpoolP160` or `brainpoolP192`. The same numbers also size other things, which is why the rule's kind is `review`. The question for each hit is whether the number is really the size of an RSA, DSA or DH key, or the choice of a curve. When it is, the key is too small: a 1024-bit RSA key is no longer safe, and 2048 bits is today's floor.

## When a hit is a finding

- **An RSA, DSA or Diffie-Hellman key below 2048 bits.** NIST has disallowed these sizes for years. 2048 is today's floor, and 3072 or more is the usual choice for keys meant to last. RSA 1024 is typically Medium.
- **A curve below 224 bits**, from the list above.

## When it is harmless

- **The number sizes something else.** A PBKDF2 output length written as `keySize: 512 / 32` in CryptoJS, or a buffer size in a variable called `bits`.
- Tests and fixtures.

## What to do instead

Generate RSA keys of 3072 bits, or use an elliptic curve such as P-256 or Ed25519. In Node.js:

```js
const crypto = require('node:crypto');
const rsa = crypto.generateKeyPairSync('rsa', { modulusLength: 3072 });
const ec = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' });
const ed = crypto.generateKeyPairSync('ed25519');
```

On the command line:

```bash
openssl genrsa -out key.pem 3072
ssh-keygen -t ed25519 -f id_ed25519
```

In Python's `cryptography` package, pass `key_size=3072` to `rsa.generate_private_key`. In Go, `rsa.GenerateKey(rand.Reader, 3072)`. For Diffie-Hellman in Node.js, use the `'modp14'` group or larger.

A new key is a rotation. Issue the new key or certificate, let verifiers accept both for a period, use only the new one, then retire the old one. Data encrypted to the old key has to be decrypted and encrypted again.

## What the rule cannot see

- **A size held in a constant.** `const KEY_BITS = 1024` and then `modulusLength: KEY_BITS` is not listed. `RSA` lists the `modulusLength` line, so follow the name.
- **Other variable names.** `kpg.initialize(1024)` and `keyPairGenerator.initialize(1024)` are listed; `gen.initialize(1024)` is not.
- **Some command-line and Java forms.** `keytool ... -keysize 1024`, `openssl genpkey -pkeyopt rsa_keygen_bits:1024` and `new RSAKeyGenParameterSpec(1024, ...)` are not listed. Search build scripts and Java code for them by hand.
- **Curves at 224 bits or more**, such as `secp224r1` and `secp256k1`, are left alone on purpose. Judge unusual curves by hand.

## References

- [cryptography: RSA](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/)
- [NIST SP 800-131A Rev. 2: Transitioning the Use of Cryptographic Algorithms and Key Lengths](https://csrc.nist.gov/pubs/sp/800/131/a/r2/final)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
