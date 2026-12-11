---
title: bcrypt cost, PBKDF2 iterations: is the work factor enough?
description: bcrypt cost, PBKDF2 iterations, scrypt and Argon2 parameters: how to judge the algorithm and work factor at each password-hashing call, and what to use.
languages: JavaScript, TypeScript, Python, Java, Kotlin, C#, Go, PHP, Ruby
related: PY_HASH, HASH_OTHER, KEY_LITERAL, HARD_KEY, PHP_CRYPTO, JAVA_DOTNET_CRYPTO
cwe: CWE-916
---

`KDF` finds password hashing and key derivation: `pbkdf2` and `scrypt` calls, `argon2`, bcrypt's `hash`, `genSalt` and `gensalt`, salt-round constants such as `SALT_ROUNDS`, Java's `PBEKeySpec`, `SecretKeyFactory.getInstance` and Spring's `*PasswordEncoder`, .NET's `Rfc2898DeriveBytes` and `PasswordDeriveBytes`, Go's `GenerateFromPassword` and `pbkdf2.Key`, PHP's `hash_pbkdf2` and Ruby's `BCrypt::`. The rule's kind is `review`. Read each hit for two things: the algorithm and the work factor, such as the bcrypt cost or the PBKDF2 iteration count.

## When a hit is a finding

- **bcrypt with a cost below 10.** A cost of 12 or more is a reasonable target. Look for the number in the call, a constant or the configuration. When the code pre-hashes or joins values before bcrypt, keep in mind that bcrypt reads only the first 72 bytes.
- **PBKDF2 with a low iteration count.** A few thousand iterations is a finding. In Java the digest is in the algorithm name (`PBKDF2WithHmacSHA1`) and the count in the `PBEKeySpec`. PBKDF2 over HMAC-SHA1 is not broken by SHA-1's collisions, so judge the count, against the current figure in the OWASP cheat sheet. In .NET, `new Rfc2898DeriveBytes(password, salt)` with no further arguments uses HMAC-SHA1 and 1,000 iterations, which is a finding; Microsoft marks the constructors obsolete in favour of the static `Rfc2898DeriveBytes.Pbkdf2`.
- **scrypt or Argon2 with toy cost parameters** copied from a tutorial.
- **Deprecated or unmaintained wrappers**: `bcrypt-nodejs`, PBKDF1 (`PasswordDeriveBytes` in .NET), `PBEWithMD5AndDES`.
- **Encoders that are weak or do nothing**: Spring's `NoOpPasswordEncoder` (plain text), `Md5PasswordEncoder`, `ShaPasswordEncoder` and `StandardPasswordEncoder`.
- **A hardcoded or shared salt.** A literal shows up under `KEY_LITERAL` or `HARD_KEY`. One salt for all users defeats the purpose of salting. A `KEY_LITERAL` hit on PHP's `hash_pbkdf2('sha256', ...)` is only the algorithm name, so check the salt argument itself.

## When it is harmless

- Current algorithms with current parameters.
- Migration code that verifies with an old scheme and re-hashes at login. That is good practice. Report how many accounts could still be on the old scheme only if you can see it.
- An import or a `PasswordEncoder` declaration with nothing configured on it.

## What to do instead

Use Argon2id, scrypt or bcrypt through a maintained library, with the parameters from the OWASP Password Storage Cheat Sheet. In Python, with the standard library:

```python
import hashlib, hmac, os   # Apple's /usr/bin/python3 has no hashlib.scrypt: use a Python built with OpenSSL

N, R, P = 2**17, 8, 1    # 128 MiB for each hash. maxmem below is the ceiling: raise it with the cost

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, maxmem=2**30, dklen=32)
    return f"scrypt${N},{R},{P}${salt.hex()}${key.hex()}"

def check_password(password: str, stored: str) -> bool:
    _, cost, salt, key = stored.split("$")
    n, r, p = map(int, cost.split(","))
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=n, r=r, p=p, maxmem=2**30, dklen=32)
    return hmac.compare_digest(actual, bytes.fromhex(key))
```

Store the algorithm and parameters with each hash, as the string above does, so that old and new can coexist. Re-hash at the next login, write only the new format, then remove the old scheme. [Migrating password hashes](/weak-crypto-scan/migrate-password-hashes/) covers stored MD5 or SHA-1 hashes.

## What the rule cannot see

- PHP's `password_hash` (under `PHP_CRYPTO`) and Django's `Argon2PasswordHasher`.
- passlib's `CryptContext(...)` and Werkzeug's `generate_password_hash(...)`. The calls fire no rule unless the line names `argon2` (listed here); `passlib`, `werkzeug.security` or a `pbkdf2_sha...` scheme (under `PY_CRYPTO`); or a quoted weak hash name such as `'md5'` (under `HASH_NAME`). passlib's `bcrypt.using(rounds=...).hash(` is missed, though `bcrypt.hash(` fires here. Their imports are listed under `PY_CRYPTO`: follow each to the call that sets the scheme and its cost.
- A work factor kept in another file. Follow the variable.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [Microsoft Learn: Rfc2898DeriveBytes](https://learn.microsoft.com/en-us/dotnet/api/system.security.cryptography.rfc2898derivebytes)
- [Spring Security: Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html)
- [CWE-916: Use of Password Hash With Insufficient Computational Effort](https://cwe.mitre.org/data/definitions/916.html)
