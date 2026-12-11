---
title: AES_ENCRYPT in MySQL and gen_salt('md5') in pgcrypto
description: AES_ENCRYPT, DES_ENCRYPT and pgcrypto gen_salt('md5') in SQL: when crypto inside the database is a finding, when it is harmless, and what to do instead.
languages: SQL
related: HASH_NAME, MD5_CALL, KEY_LITERAL, ECB, KDF, CIPHER_ALGO
cwe: CWE-327, CWE-916
---

`SQL_CRYPTO` finds cryptography done inside the database: MySQL's `AES_ENCRYPT`, `AES_DECRYPT`, `DES_ENCRYPT`, `DES_DECRYPT` and `OLD_PASSWORD`, pgcrypto's `gen_salt` with `md5`, `des` or `xdes`, Oracle's `DBMS_OBFUSCATION_TOOLKIT`, and legacy `DBMS_CRYPTO` constants. It matches in `.sql` files and in query strings inside application code. The rule's kind is `review`: ask what the data is and where the key lives.

## When a hit is a finding

- **`AES_ENCRYPT` with the default mode.** MySQL's documentation gives `aes-128-ecb` as the default of `block_encryption_mode`, so equal values give equal ciphertext unless another mode is set.
- **A key that is a literal** in the query or in application config. Judge it as `KEY_LITERAL`.
- **A key that travels in the query text.** MySQL's documentation warns that values passed to its encryption functions appear in any logs they are written to.
- **`DES_ENCRYPT` and `OLD_PASSWORD`**, both legacy.
- **pgcrypto `gen_salt('md5')`, `gen_salt('des')` or `gen_salt('xdes')` for passwords.** These are weak password hashes, and pgcrypto's own table shows `des` and `xdes` using at most eight characters of the password.
- **`DBMS_OBFUSCATION_TOOLKIT`**, which Oracle's documentation says `DBMS_CRYPTO` replaces, and `DBMS_CRYPTO` with DES, 3DES or RC4. MD4, MD5 and SHA-1 hashes follow the hashing rules: a finding when they protect passwords or signatures.

## When it is harmless

- `gen_salt('bf', cost)`. That is bcrypt: fine with a reasonable cost.
- Migration code that decrypts the old format to re-encrypt it.
- Test fixtures and seed data.

## What to do instead

For passwords in PostgreSQL, use bcrypt and check against the stored hash:

```sql
UPDATE users SET pw = crypt($1, gen_salt('bf', 12)) WHERE id = $2;
SELECT pw = crypt($1, pw) AS ok FROM users WHERE id = $2;
```

The password still reaches the server in the clear. pgcrypto's documentation says to connect locally or over SSL and trust the administrators, or do the work in the application. Statement logging can write it to the server log: `log_parameter_max_length = 0` hides bind parameters, but not a password that the driver merged into the statement text, as psycopg2 does. Rehash each password at the next login, and drop the old hashes once no account uses them. For field encryption, move the work out of the database: encrypt in the application with AES-GCM and a key from a secret manager, so the key never appears in SQL. Existing rows need a migration: read both formats, write only the new one, then remove the old.

## What the rule cannot see

- `SET block_encryption_mode` does not fire this rule, so a hit cannot tell you which mode is in force. Look in session code and server configuration. A quoted mode name shows up under `CIPHER_ALGO`, except for `cfb1` and `cfb128`.
- pgcrypto's `crypt(` call is listed under `PHP_CRYPTO`, whose pattern matches the name.
- pgcrypto's raw `encrypt(` and `encrypt_iv(` fire no rule unless the cipher name also fires `ECB` or `CIPHER_ALGO`. pgcrypto's documentation says they use the key directly and have no integrity check, so treat them like `AES_ENCRYPT`. `pgp_sym_encrypt` and SQL Server's `ENCRYPTBYPASSPHRASE` are not matched either. `HASHBYTES('MD5', ...)` shows up under `HASH_NAME`, and `MD5(` and `SHA1(` under `MD5_CALL`.
- With masking on, a query string in application code can be masked in full: open the file.

## References

- [Encryption and Compression Functions, MySQL Reference Manual](https://dev.mysql.com/doc/refman/en/encryption-functions.html)
- [pgcrypto, PostgreSQL documentation](https://www.postgresql.org/docs/current/pgcrypto.html)
- [Logging settings, PostgreSQL documentation](https://www.postgresql.org/docs/current/runtime-config-logging.html)
- [Differences from psycopg2, Psycopg documentation](https://www.psycopg.org/psycopg3/docs/basic/from_pg2.html)
- [DBMS_CRYPTO, Oracle Database documentation](https://docs.oracle.com/en/database/oracle/oracle-database/19/arpls/DBMS_CRYPTO.html)
