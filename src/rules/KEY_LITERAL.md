---
title: createHmac('sha256', 'secret') and jwt.sign: literal keys
description: A string literal passed as the key to createHmac, jwt.sign or AES.new: when it is a finding, when it is only a test double, and how to load the key instead.
languages: JavaScript, TypeScript, Python, PHP, Java, Kotlin, Go, Ruby
related: HARD_KEY, SECRET_DEFAULT, JWT_SIGN, JWT_VERIFY, CIPHER_IV, KDF, KEY_ASSIGN
cwe: CWE-321, CWE-798
---

`KEY_LITERAL` fires when a string literal sits where a key or password belongs: `createHmac('sha256', '...')`, `createCipheriv`, `jwt.sign(payload, '...')` and `jwt.verify`, CryptoJS, `pbkdf2` and `scrypt`, Python's `AES.new(b'...')`, `hmac.new` and `Fernet`, Java's `new SecretKeySpec("...".getBytes(), ...)` and `Algorithm.HMAC256`, Go's `aes.NewCipher([]byte("..."))` and `hmac.New`, PHP's `hash_hmac` and `openssl_encrypt`, and Ruby's `OpenSSL::HMAC`. JWT algorithm names such as `'HS256'` are not taken for keys.

The rule's kind is `weak`, and a hit is usually the real thing. Ask of each one: is this a test double, and where else does the same literal appear? The scanner masks the value in its output, and `--mask` prints a whole file the same way, for reading the code around a hit.

## When a hit is a finding

- **The call is in code that ships**: an HMAC over a webhook or callback, a JWT signing or verifying key, a cipher key. A live key that signs sessions or tokens, or guards money or personal data, is Critical. Encryption of sensitive data with a hardcoded key is High.
- **A literal password goes into `pbkdf2` or `scrypt`.** The derived key is then only as secret as the source code.

Rate by exposure as well: the same hardcoded HMAC key is worse on a public callback endpoint than in a nightly batch job. The same literal in other repositories widens the blast radius.

## When it is harmless

- A test double in a unit test, or a fixture or example that does not ship. Confirm with the imports or the build config before you drop it.

## What to do instead

First rotate the key, then remove it and load it from the environment or a secret manager. Deleting the line alone leaves the key in git history. Fail at startup when it is missing:

```js
const crypto = require('node:crypto');

const webhookSecret = process.env.WEBHOOK_SECRET;
if (!webhookSecret) throw new Error('WEBHOOK_SECRET is not set');
const sig = crypto.createHmac('sha256', webhookSecret).update(body).digest('hex');
```

```python
import hashlib, hmac, os

key = os.environ["WEBHOOK_SECRET"].encode()  # KeyError when it is not set
mac = hmac.new(key, msg, hashlib.sha256).hexdigest()
```

When the key encrypts stored data or signs long-lived tokens, rotation is a migration: accept both keys for a period, write only with the new one, then remove the old.

## What the rule cannot see

- A key held in a constant and passed by name, as in `createHmac('sha256', KEY)`. The constant itself may show up under `HARD_KEY` or `KEY_ASSIGN`.
- Literals shorter than four characters.
- A literal salt passed to `pbkdf2` or `scrypt`. Only the first argument is read; `KDF` lists the call, and a fixed salt shared by all users defeats the purpose of salting.
- .NET key constructors such as `new HMACSHA256(Encoding.UTF8.GetBytes("..."))`.

## References

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [CWE-321: Use of Hard-coded Cryptographic Key](https://cwe.mitre.org/data/definitions/321.html)
