---
title: openssl enc without -pbkdf2, and -md5 or -sha1 in scripts
description: openssl enc with a password and no -pbkdf2, openssl req -sha1 and openssl des3 in shell scripts and CI: when each is a finding, when harmless, and the fix.
languages: Shell, YAML, Config files
related: SIG_ALG_WEAK, CIPHER_ALGO, KDF, KEY_SIZE, SECRET_DEFAULT, PRIVKEY, TLS_OLD
cwe: CWE-327, CWE-916
---

`OPENSSL_CLI` finds `openssl` on a command line in shell scripts, Dockerfiles and CI pipelines. Markdown files are excluded by default. It flags three shapes: any `openssl enc`, a cipher used as a sub-command (`openssl des3`, `openssl bf`, `openssl rc4`, `openssl aes-256-cbc`), and any sub-command followed on the same line by `-md5`, `-md4`, `-sha1`, `-des`, `-des3`, `-rc4`, `-rc2` or `-bf`. The rule's kind is `review`: the question is whether the command makes something that has to resist an attacker.

## When a hit is a finding

- **`-md5` or `-sha1` on `req`, `x509`, `ca` or `dgst`** that makes a certificate or a signature. Judge it as `SIG_ALG_WEAK`.
- **`openssl enc` or a cipher sub-command with a password** (`-k`, `-pass`) and neither `-pbkdf2` nor `-iter`. The key then comes from the password with a single hash round, which makes guessing cheap.
- **DES, 3DES, RC4, RC2 or Blowfish** as the cipher.
- **The password in the command itself**, as in `-pass pass:...` or `-k ...`. The OpenSSL manual warns that other programs such as `ps` can see it, and a committed one is a committed secret.

## When it is harmless

- A fingerprint printed with `-sha1`, as in `openssl x509 -noout -fingerprint -sha1`.
- `openssl enc` with `-K` and `-iv` from secret variables uses a key, not a password, so the key-derivation concern does not apply. The key is still on the command line, where `ps` can read it, and the IV must change for every file. Rate it by who can see the process list on that host.
- `openssl enc -pbkdf2 -iter ...` with the password read from a file. The rule lists every `openssl enc`, so this still shows up.

## What to do instead

Use SHA-256 for certificates and digests, and PBKDF2 for password-based encryption. Take the iteration count from the OWASP Password Storage Cheat Sheet:

```bash
openssl enc -aes-256-cbc -pbkdf2 -iter "$KDF_ITER" -salt -in backup.tar -out backup.tar.enc -pass file:"$BACKUP_PASS_FILE"
openssl req -x509 -sha256 -newkey rsa:3072 -noenc -keyout key.pem -out cert.pem -subj "/CN=api.example"
openssl dgst -sha256 release.tgz
```

`-noenc` needs OpenSSL 3; older releases call it `-nodes`. `openssl enc` adds no integrity check, and its manual says it does not support GCM or CCM. Files that must not be altered need a signature or MAC as well. Backups already encrypted the old way need a migration: decrypt them with the old options, re-encrypt with the new ones, and keep the old command until the last old file is gone.

## What the rule cannot see

- **A command split over lines.** In `openssl req -x509 \` followed by `-sha1` on the next line, the rule sees no digest.
- **Other spellings.** `openssl ca -md md5`, `openssl passwd -1` and `openssl pkcs12 -descert` fire no rule. A small RSA key in `openssl genrsa` shows up under `KEY_SIZE`.

## References

- [openssl-enc, OpenSSL documentation](https://docs.openssl.org/master/man1/openssl-enc/)
- [openssl-passphrase-options, OpenSSL documentation](https://docs.openssl.org/master/man1/openssl-passphrase-options/)
- [openssl-req, OpenSSL documentation](https://docs.openssl.org/master/man1/openssl-req/)
- [Password Storage Cheat Sheet, OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
