---
title: BEGIN RSA PRIVATE KEY committed to a git repository
description: BEGIN RSA PRIVATE KEY or another PEM private key in a tracked file: how to tell a test key from a real one, and how to rotate and remove a real one.
languages: Any
related: HARD_KEY, KEY_LITERAL, SECRET_DEFAULT, SIGN, KEY_SIZE, RSA
cwe: CWE-321, CWE-540
---

`PRIVKEY` fires on a private key header in any tracked file: `-----BEGIN PRIVATE KEY`, alone or with `RSA`, `EC`, `DSA`, `OPENSSH`, `ENCRYPTED` or `PGP` in front of `PRIVATE KEY`, as in `-----BEGIN RSA PRIVATE KEY`. It finds key files such as `server.key` and `id_ed25519`, keys pasted into source code, and service-account JSON files. Public keys and certificates are not flagged. When the header sits on a line longer than 1500 bytes, as in a one-line JSON file, the scanner still reports `PRIVKEY` and leaves the key material out.

The rule's kind is `weak`. The question for each hit: is this a fixture generated for the test suite, a sample from documentation, or a real key?

## When a hit is a finding

- **A real key in code or configuration that ships.** Check what it is for (TLS, JWT signing, SSH, a cloud service account) and whether code loads it. A service-account JSON file carries a private key plus the identity it belongs to.
- A live key that signs sessions or tokens, or guards money or personal data, is Critical. If you cannot tell whether it is live, report it as committed, unconfirmed whether live, rate it for the live case, and name who can confirm.
- An `ENCRYPTED PRIVATE KEY` is protected by a passphrase. Look for that passphrase as well: stored next to the key, it protects nothing.

## When it is harmless

- A key generated for the test suite that nothing else uses. The rule does not skip test folders, so these show up.
- A sample key copied from documentation.

## What to do instead

For a real key, rotate it first: issue a new key pair, replace certificates and registered public keys, and revoke the old one. Then remove the file and load the key at runtime from a secret manager or a mounted file. Deleting the file alone leaves the key in git history.

```js
const crypto = require('node:crypto');
const fs = require('node:fs');

const privateKey = crypto.createPrivateKey(fs.readFileSync(process.env.SIGNING_KEY_FILE));
```

Tests do not need a committed key. Make one when the test runs:

```js
const crypto = require('node:crypto');

// Made fresh for each test run, never written to the repository.
const { privateKey, publicKey } = crypto.generateKeyPairSync('ed25519');
```

This line shows up under `RSA`, which lists every key generation. That is expected.

## What the rule cannot see

- Keys without a PEM header: PuTTY `.ppk` files, JSON Web Keys, binary key stores and DER files (`.p12`, `.pfx`, `.jks`, `.der`), and base64 key material stored without its header lines.
- Git history. The scanner reads one commit; a history scanner such as gitleaks or TruffleHog covers the rest.
- Markdown files, which are left out by default, so a key pasted into a README is not read.

## References

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [CWE-321: Use of Hard-coded Cryptographic Key](https://cwe.mitre.org/data/definitions/321.html)
