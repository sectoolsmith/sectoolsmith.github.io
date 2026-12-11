---
title: from Crypto.Cipher import AES: what to check in Python
description: from Crypto.Cipher import AES, Fernet, PyJWT and passlib in Python: which library it is, when a cipher or mode is a finding, and what to use instead.
languages: Python
related: PY_HASH, ECB, KDF, JWT_DECODE, RSA, KEY_LITERAL, CIPHER_ALGO
cwe: CWE-327
---

`PY_CRYPTO` lists the places where Python code pulls in cryptography: `from Crypto` and `import Crypto` (PyCrypto or PyCryptodome, as in `from Crypto.Cipher import AES`), `from cryptography`, `Fernet`, `import jwt`, `from jose`, `passlib`, `werkzeug.security`, Django's `make_password` and `pbkdf2_sha*` names. It also lists some primitives by name: `DES.new`, `DES3.new`, `ARC4`, `Blowfish`, `MODE_ECB`, `MODE_CBC`, `MODE_CTR`, `MODE_GCM` and `PKCS1_v1_5`. The rule's kind is `inventory`: a hit shows where crypto happens, and is not a problem in itself. Read each one against the matching rule group.

## What to check

1. **Which library `from Crypto` is.** It may be PyCrypto, whose last release on PyPI is from 2014 and which has known vulnerabilities, or PyCryptodome, which is maintained. The requirements or lock file says which. If it is PyCrypto, say so in the report.
2. **The cipher.** `DES`, `DES3`, `ARC4` and `Blowfish` are legacy. `MODE_ECB` is a finding and also fires `ECB`. `MODE_CBC` and `MODE_CTR` give no integrity: ask what happens when an attacker flips bits, and look for a MAC over IV and ciphertext. `MODE_GCM` is a good choice, as long as the nonce is unique per message and the tag is verified on decrypt.
3. **`PKCS1_v1_5`.** For encryption it is exposed to Bleichenbacher-style attacks when an attacker can submit ciphertexts and see errors, so prefer OAEP. For signatures it is still acceptable. Read which one the code does.
4. **Password hashing** (`passlib`, `werkzeug.security`, `make_password`, `pbkdf2_sha*`). Check the algorithm and the work factor as described for `KDF`.
5. **JWT** (`import jwt`, `from jose`). Follow the import to the `decode` calls and judge them under `JWT_DECODE`.
6. **`Fernet`** is a sound high-level choice. Check where its key comes from.

## What to do instead

Nothing, when the checks pass. To replace a legacy cipher or an unauthenticated mode, Fernet from the `cryptography` package encrypts and authenticates in one call. Load the key from the environment or a secret manager. Records encrypted the old way need a migration: decrypt with the old scheme and accept both for a period, write only Fernet, then remove the old code.

```python
import os
from cryptography.fernet import Fernet

f = Fernet(os.environ["DATA_KEY"])
token = f.encrypt(b"card number")
plain = f.decrypt(token)
```

## What the rule cannot see

- **Other languages.** The pattern is not limited to Python. It also lists `import jwt from` in JavaScript, `import CryptoKit` in Swift, PHP's `MCRYPT_MODE_CBC` and Ruby's `OpenSSL::Cipher::DES.new`.
- **The `cryptography` primitives API.** `import cryptography` on its own, and `Cipher(algorithms.AES(key), modes.ECB())`, fire no rule at all. Search for `modes.` by hand.
- **Other modes.** `MODE_EAX` and `MODE_OCB` are not listed.
- **`hashlib`.** `hashlib.md5`, `hashlib.sha1` and `hashlib.new('md5')` show up under `PY_HASH`, `hashlib.pbkdf2_hmac` and `hashlib.scrypt` under `KDF`, and `hashlib.file_digest(f, 'md5')` under `HASH_NAME`. `sha256`, `blake2b` and the other digests fire no rule. Neither do `hashlib.new('MD5')` and `hashlib.new('sha-1')`, where the name is spelt another way, or a call through an alias of the module such as `hl.md5(data)`.

## References

- [Fernet (symmetric encryption), cryptography documentation](https://cryptography.io/en/latest/fernet/)
- [pycrypto, PyPI](https://pypi.org/project/pycrypto/)
- [PKCS#1 v1.5 encryption (RSA), PyCryptodome documentation](https://www.pycryptodome.org/src/cipher/pkcs1_v1_5)
