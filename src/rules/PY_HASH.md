---
title: hashlib.md5 and hashlib.sha1 in Python and Django
description: hashlib.md5, hashlib.sha1, SHA-1 HMACs and Django's MD5 password hashers: when a hit is a finding, when usedforsecurity=False makes it harmless, and the fix.
languages: Python
related: KDF, HASH_NAME, MD5_CALL, PY_CRYPTO, HMAC_WEAK, SIG_ALG_WEAK
cwe: CWE-328, CWE-916
---

`PY_HASH` finds MD5 and SHA-1 in Python: `hashlib.md5`, `hashlib.sha1`, `hashlib.new('md5')`, `digestmod='sha1'`, the `cryptography` package's `hashes.MD5()` and `hashes.SHA1()`, PyCrypto's `MD5.new` and `SHA.new`, and Django's `MD5PasswordHasher`, `SHA1PasswordHasher`, their unsalted variants and `CryptPasswordHasher`. The rule's kind is `weak`. Ask of each hit what the hash protects.

## When a hit is a finding

- **Passwords, PINs or security answers.** A fast hash can be tried billions of times a second, and a salt does not change that. A Django MD5 or SHA1 hasher in `PASSWORD_HASHERS` that is used to store passwords is this case.
- **Signatures and integrity checks** over input an attacker picks.
- **Tokens from guessable input**, such as `hashlib.md5((email + str(time.time())).encode())`. Report it as a predictable token: a stronger hash would not fix it.
- **Home-made MACs**: a hash over a secret joined to a message, instead of `hmac`.

`hmac.new(key, msg, hashlib.sha1)` is milder: HMAC does not rely on collision resistance. Rate it Low unless the key is also weak.

## When it is harmless

- `hashlib.md5(data, usedforsecurity=False)` is the author stating there is no security purpose. Verify that, then drop the hit.
- `PBKDF2SHA1PasswordHasher`, which is in Django's default list, also fires. It is PBKDF2 over HMAC-SHA1, which SHA-1's collisions do not break: judge it as described under `KDF`.
- Cache keys, file de-duplication and content addressing, where nobody gains from a collision.
- Algorithms a third party dictates, reported as such with the provider named.
- Tests and fixtures.

## What to do instead

Use SHA-256, and `hmac` with a constant-time comparison when a key is involved:

```python
import hashlib, hmac

digest = hashlib.sha256(data).hexdigest()

mac = hmac.new(key, message, hashlib.sha256).hexdigest()
if not hmac.compare_digest(mac, received_mac):
    raise PermissionError("bad signature")
```

For passwords, use `hashlib.scrypt` or a maintained Argon2id or bcrypt library (see `KDF`). In Django, put a modern hasher first in `PASSWORD_HASHERS`: Django re-hashes a password with it at the next login, as long as the old hasher stays in the list. Django's documentation also shows how to wrap old MD5 hashes so that accounts that never log in are upgraded too. [Migrating password hashes](/weak-crypto-scan/migrate-password-hashes/) covers moving stored MD5 or SHA-1 hashes without a mass reset outside Django.

## What the rule cannot see

- `hashlib.new('SHA1')` in capitals and `hashlib.new(name='md5')`. The second fires `HASH_NAME`, the first nothing.
- `from hashlib import md5` and then `md5(data)`: the call fires `MD5_CALL`.
- `hmac.new(key, msg, 'md5')` with the name as a plain string fires `HASH_NAME`.
- `hashlib.new('ripemd160')` and other weak names passed to `hashlib.new` are not reported by any rule.

## References

- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html)
- [Python hmac documentation](https://docs.python.org/3/library/hmac.html)
- [Django: Password management](https://docs.djangoproject.com/en/stable/topics/auth/passwords/)
