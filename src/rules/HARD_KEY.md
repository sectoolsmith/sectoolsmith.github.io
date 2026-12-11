---
title: Hardcoded secret in source code: keys, salts and IVs
description: A secret, key, salt or IV written as a string literal in source code: how to tell a real secret from a placeholder, and how to rotate and move it out.
languages: Any
related: KEY_LITERAL, KEY_ASSIGN, SECRET_DEFAULT, PRIVKEY, STATIC_IV, KDF
cwe: CWE-798, CWE-321
---

`HARD_KEY` looks for a hardcoded secret: it fires when a name that sounds like a secret is assigned a quoted value of eight characters or more. The names include `secret`, `privateKey`, `encryptionKey`, `hmacKey`, `signingKey`, `jwtKey`, `passphrase`, `salt` and `iv`, followed by `=`, `:`, `:=` or `=>`. It also reads `Buffer.from('...')`, Go's `[]byte("...")`, .NET's `GetBytes("...")` and Python's `b'...'`. The kind is `weak`, but a name alone says little, so expect more false positives than from `KEY_LITERAL`. Ask of each hit: is this a real secret that the code uses?

The scanner masks the value in its output. Its `--mask` option prints a whole file with such values masked, for reading the code around a hit.

## When a hit is a finding

- A long, random-looking value in code that ships. Follow the name to its use.
- The value signs sessions or tokens, or guards money or personal data. A live secret of that kind is Critical. Encryption of sensitive data with a hardcoded key is High.
- A fixed `salt` shared by all users, which defeats the purpose of salting, or a fixed `iv`, which makes CBC deterministic.

Whether the secret is live sets the severity. If you cannot tell, report it as committed, unconfirmed whether live, rate it for the live case, and name who can confirm.

## When it is harmless

- Placeholders such as `changeme` or `your-secret-here`.
- Names of secrets rather than secrets: `secretName: 'prod/api/key'`, a header name such as `'X-Webhook-Secret'`, field names and i18n keys.
- Public identifiers that are not secret at all.
- Tests, fixtures and examples. Confirm with the imports or the build config that the file does not ship.

## What to do instead

First rotate the value, then remove it and load it from the environment or a secret manager. Deleting the line alone leaves the value in git history. Fail at startup when it is missing:

```js
const encryptionKey = process.env.ENCRYPTION_KEY;
if (!encryptionKey) {
  throw new Error('ENCRYPTION_KEY is not set');
}
```

```python
import os

SECRET_KEY = os.environ["SECRET_KEY"]  # KeyError at startup when it is not set
```

When the key encrypts stored data or signs long-lived tokens, rotation is a migration: accept both keys for a period, write only with the new one, then remove the old.

## What the rule cannot see

- Unquoted values, as in a YAML line `jwt_secret: value` or a `.env` line `JWT_SECRET=value`. Quoted ones match.
- Values shorter than eight characters, and values that contain a space or punctuation outside `+ / = _ - ! @ # $ % ^ & * .`, such as a colon, a comma or a question mark.
- A key held under a neutral name such as `DEFAULT`. A name ending in `key` may still show up under `KEY_ASSIGN`.
- Git history. The scanner reads one commit.

## References

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [CWE-798: Use of Hard-coded Credentials](https://cwe.mitre.org/data/definitions/798.html)
