---
title: Migrate MD5 or SHA-1 password hashes to Argon2id or bcrypt
description: How to move stored MD5 or SHA-1 password hashes to a real password hash without a mass reset: re-hash at login, or wrap every old hash now.
crumb: Migrate password hashes
---

This page applies when a hit on MD5, SHA-1 or another fast hash turns out to be password storage: hashes that a login compares against. Anyone with a copy can test guesses against a fast hash at great speed. The fix is a password hash such as Argon2id, scrypt or bcrypt, and it can be rolled out without asking every user for a new password.

## Two ways to migrate

**Re-hash at the next successful login.** At login the application has the password in hand. Check it against the old hash, and if it matches, write the new hash over the old one. No batch job is needed, but each old hash stays until its user logs in again.

**Wrap every stored hash now.** A one-off job computes the new password hash over each stored old hash, for example `scrypt(md5_hex)`, and replaces the old value. At login, hash the password with the old function, check the result with the new one, and on a match store a direct hash of the password. No bare fast hash is left in the live table. The Django documentation shows the same pattern with PBKDF2 over MD5, and warns that the job takes minutes for a few thousand users. OWASP notes that layering "can make the hashes easier to crack", which is why wrapped values are replaced at the next login.

**Accounts that never log in again** keep their old or wrapped hash either way. OWASP describes the remedy: after a long inactivity, delete the stored hash and require a password reset. Users and support staff may read a mass expiry as a sign of a breach.

## What goes wrong in practice

- **No record of the scheme.** Each row has to say how it was hashed, in a separate column or a prefix such as Django's `<algorithm>$<iterations>$<salt>$<hash>`.
- **The cost is not stored.** Keep the algorithm and parameters in the stored value, as the PHC string format does, so that raising the cost later is another re-hash at login.
- **A late write overwrites a newer hash.** A user can change their password while the wrapping job runs, or between the check and the write of a re-hash at login. If a value made from the old password is then written over the new hash, the old password works again and the new one does not. In both places, replace a row only if it still holds the value that was read, for example with `UPDATE users SET pw = ? WHERE id = ? AND pw = ?`.
- **The login path rebuilds a different value.** The job wraps the stored text as it stands, so the login path has to recompute exactly that text: the same encoding, the same letter case and any old salt. Upper-case hex, base64 or a salted `md5(salt + password)` each need their own handling. Test the job and a login on a copy of real rows first.
- **Raw bytes fed to bcrypt.** Most bcrypt implementations read at most 72 bytes, and the original bcrypt takes the password as a null-terminated string, so a raw binary hash is cut at its first zero byte. OWASP advises printable encoding such as base64. A hex MD5 (32 characters) or SHA-1 (40 characters) fits within 72 bytes.
- **Password shucking.** When the inner hash is unsalted, an attacker holding a leaked MD5 or SHA-1 of the same password from another breach can test it directly against the wrapped value. Cracking the password then comes down to cracking the inner hash. OWASP names a pepper, a secret kept outside the database, as the mitigation.
- **Memory under load.** A memory-hard hash takes its memory on every login: scrypt with N=2^17 and r=8 needs 128 MiB while it runs. Size the setting against peak concurrent logins and the memory limit of the process, and rate-limit the login endpoint. OWASP warns that a work factor set too high lets an attacker exhaust the server with login attempts.
- **Comparisons that leak timing.** Compare hashes with Python's `hmac.compare_digest` or Node's `crypto.timingSafeEqual`, not with `==`. Django also warns that logins for users on an old algorithm take a different time from logins for unknown users, which can reveal which accounts exist.
- **Copies of the old hashes.** Converting the live table changes nothing in backups, replicas, exports, logs or analytics copies that already hold them. Find those and remove or expire them too.

## Steps

1. Choose the algorithm and its parameters. At the time of writing, the OWASP cheat sheet recommends Argon2id with at least 19 MiB of memory, two iterations and one degree of parallelism, then scrypt with N=2^17, r=8 and p=1, and bcrypt with a work factor of at least 10 only for legacy systems where Argon2 and scrypt are not available. Check the current version.
2. Mark the scheme on every row, and let the login accept both schemes.
3. Write only the new scheme for new passwords and password changes.
4. Re-hash at login, or run the wrapping job and then re-hash at login.
5. Count the rows left on an old scheme, and once the number stops falling, decide on resets.
6. Remove the old verification code, and deal with the copies listed above.

## Example: verify and upgrade at login

This example uses only Python's standard library (`hashlib.scrypt`). In production a maintained Argon2id or bcrypt library is the usual choice. The parameters follow the OWASP scrypt minimum. OpenSSL refuses them under its default memory limit of 32 MiB, hence `maxmem`. At the time of writing, the `/usr/bin/python3` of Apple's developer tools is built against LibreSSL and has no `hashlib.scrypt`, so the example stops there with `AttributeError`.

```python
import hashlib, hmac, os

COST = (2**17, 8, 1)                # scrypt N, r, p: the minimum named by OWASP at the time of writing
CAP = 1024**3                       # the most memory one hash may take: 1 GiB. This COST takes 128 MiB

def scrypt(data, salt, cost):
    n, r, p = cost
    return hashlib.scrypt(data, salt=salt, n=n, r=r, p=p, maxmem=CAP)

def make(scheme, data):             # stored value: scheme$n,r,p$salt$hash
    salt = os.urandom(16)
    return "$".join((scheme, "%d,%d,%d" % COST, salt.hex(), scrypt(data, salt, COST).hex()))

def wrap_md5(md5_hex):              # the one-off job run over every legacy row
    return make("scrypt-md5", md5_hex.lower().encode())

def login(stored, password):
    scheme, cost, salt, digest = stored.split("$")
    if scheme not in ("scrypt", "scrypt-md5"):
        return False, stored
    cost = tuple(int(part) for part in cost.split(","))
    data = password.encode()
    if scheme == "scrypt-md5":
        data = hashlib.md5(data).hexdigest().encode()
    ok = hmac.compare_digest(scrypt(data, bytes.fromhex(salt), cost).hex(), digest)
    if ok and (scheme, cost) != ("scrypt", COST):
        stored = make("scrypt", password.encode())   # save it only if the row is unchanged
    return ok, stored
```

A wrapped old row, a new row and a wrong password, in the same file:

```python
old = wrap_md5(hashlib.md5(b"EXAMPLE-old-password").hexdigest())
new = make("scrypt", b"EXAMPLE-new-password")
for row, attempt in ((old, "EXAMPLE-old-password"), (new, "EXAMPLE-new-password"),
                     (old, "EXAMPLE-wrong-password")):
    ok, saved = login(row, attempt)
    print(row.split("$")[0], ok, "now stored as", saved.split("$")[0], saved == row)
```

It prints `scrypt-md5 True now stored as scrypt False`, `scrypt True now stored as scrypt True` and `scrypt-md5 False now stored as scrypt-md5 True`: the old row is replaced, the new row is kept, and a wrong password changes nothing. Changing `COST` later makes `login` re-hash each row stored at another cost. `CAP` bounds the memory that a cost read from a stored value can take. A cost that needs more raises `ValueError` on every call, so raise `CAP` together with `COST`: each doubling of N doubles the memory. Keep `CAP` below the memory one login may use in your process; `hashlib` refuses a limit of 2 GiB or more. `wrap_md5` puts the old value in lower case because `login` rebuilds it as lower-case hex. A stored value that does not parse raises an exception, usually `ValueError`. The caller should treat any exception from `login` as a failed login and log only its type, because the arguments of an exception can hold the password.

## Which scanner hits lead here

A hit leads here when the hashed value is a stored password:

- `HASH_MD5` and `HASH_SHA1`: `crypto.createHash('md5')` and `crypto.createHash('sha1')` in JavaScript.
- `MD5_CALL`: bare `md5(` and `sha1(` calls, such as PHP's.
- `PY_HASH`: `hashlib.md5` and `hashlib.sha1` in Python.
- `PHP_CRYPTO`: `crypt(` and `hash('md5', ...)` in PHP.
- `KDF`: password hashing calls whose cost needs checking.

The old verification path stays a hit after the migration: the `hashlib.md5` line above is reported as `PY_HASH`. The [password hashing chapter](/weak-crypto-scan/guide/password-hashing/) of the guide says how to judge these hits.

## References

- OWASP: [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), the sections "Upgrading Legacy Hashes", "Upgrading the Work Factor" and "Pre-Hashing Passwords with bcrypt"
- Django: [Password management in Django](https://docs.djangoproject.com/en/stable/topics/auth/passwords/), "Password upgrading" and "Password upgrading without requiring a login"
- C2SP: [PHC string format](https://github.com/C2SP/C2SP/blob/main/phc-strings.md)
- Python: [hashlib.scrypt](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt) and [hmac.compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest)
- Node.js: [crypto.timingSafeEqual](https://nodejs.org/api/crypto.html#cryptotimingsafeequala-b)
