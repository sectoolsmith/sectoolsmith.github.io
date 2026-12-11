---
title: subtle.digest('SHA-1'), HASHBYTES('MD5'): weak hash names
description: 'md5' or 'SHA-1' in a string, as in subtle.digest('SHA-1') or HASHBYTES('MD5'): how to find the call that receives it, and when it is only a label.
languages: Any
related: HASH_SHA1, HASH_MD5, SIG_ALG_WEAK, MD5_LIB, KDF, PY_HASH, HASH_OTHER
cwe: CWE-328
---

`HASH_NAME` finds a weak hash named in a quoted string: `'md5'`, `'SHA-1'`, `'sha1'`, `'md4'`, `'md2'`, `'ripemd160'`, in any case. It covers code where the algorithm is passed as a value, so that no call-shaped rule can see it: WebCrypto's `subtle.digest('SHA-1')`, as in `crypto.subtle.digest('SHA-1', data)`, and `{ name: 'HMAC', hash: 'SHA-1' }`, a constant such as `HASH_ALGO = 'md5'` that is later handed to `createHash`, and SQL Server's `HASHBYTES('MD5', @input)`. The rule's kind is `review`. Find the call that receives the name, and judge that call by what it protects.

## When a hit is a finding

At the receiving call:

- **Passwords, PINs or security answers** hashed with it. Any fast hash is wrong for these, SHA-256 included.
- **Signatures or integrity checks** over input an attacker picks.
- **Tokens** built by hashing guessable input. Report those as predictable tokens.
- **HMAC with SHA-1** (`{ name: 'HMAC', hash: 'SHA-1' }`) is not broken the way bare SHA-1 is. Rate it Low unless the key is also weak.
- **A digest name passed to PBKDF2** (`pbkdf2Sync(pw, salt, n, len, 'sha1')`): judge the iteration count, as described under `KDF`.

## When it is harmless

- The name is only a label: a test title, a column name, a log message, a list of algorithms that are refused.
- The hash is a cache key, an ETag or a de-duplication key, where nobody gains from a collision.
- A third party dictates the algorithm. Report it as forced by a third party, with the provider named.

## What to do instead

Change the name to SHA-256 where the receiving call takes it. In WebCrypto:

```js
const digest = await crypto.subtle.digest('SHA-256', data);

const key = await crypto.subtle.importKey('raw', rawKey, { name: 'HMAC', hash: 'SHA-256' }, false, ['verify']);
const valid = await crypto.subtle.verify('HMAC', key, signature, data);
```

In SQL Server, use `HASHBYTES('SHA2_256', @input)` or `'SHA2_512'`. For passwords, change the scheme, not the name: Argon2id, scrypt or bcrypt. A changed hash or signature format needs a migration: accept both for a period, write only the new one, then remove the old.

## What the rule cannot see

- **Names spelled without quotes**, such as a value read from an environment variable.
- **Some calls on purpose.** A name directly inside `createHash(`, `createHmac(`, `getInstance(`, `hash(`, `hash_hmac(` or `.new(` is left to the rules for those calls. This also leaves out Python's `hashlib.new('ripemd160')`, which no rule reports.
- **Object keys.** `{ md5: '...' }` and a `"md5": "^2.3.0"` dependency line are not matched.
- **Duplicates.** `require('md5')` also fires `MD5_LIB`, and `createHash( 'sha1' )` with a space also fires `HASH_SHA1`.

## References

- [MDN: SubtleCrypto.digest()](https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/digest)
- [Microsoft Learn: HASHBYTES (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/functions/hashbytes-transact-sql)
- [CWE-328: Use of Weak Hash](https://cwe.mitre.org/data/definitions/328.html)
