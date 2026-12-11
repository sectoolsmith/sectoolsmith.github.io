---
title: Hardcoded API key in source code: secret or public?
description: An API key or other key constant written in source code: how to tell an encryption key, a secret API key and a public key apart, and what to do with each.
languages: Any
related: HARD_KEY, KEY_LITERAL, SECRET_DEFAULT, PRIVKEY
cwe: CWE-798
---

`KEY_ASSIGN` finds a hardcoded API key or other key constant. It fires when a name ending in `key`, such as `KEY`, `apiKey`, `api_key` or `client_key`, is assigned a quoted value of 16 characters or more that contains at least three digits. Names that `HARD_KEY` covers (`encryptionKey`, `secretKey`, `signingKey` and the like) are left out, as are names that say the key is public: `siteKey`, `publicKey`, `publishableKey`.

The kind is `review`: three different things land here, and the question for each hit is which one it is. The name and the vendor's documentation usually tell them apart. The scanner masks the value in its output, and `--mask` prints a whole file the same way, for reading the code around a hit.

## When a hit is a finding

- **An encryption or signing key in a constant** (`const KEY = '...'`). This is a finding, the same as `HARD_KEY`.
- **A secret API key for an outside service**: payments, messaging, a partner API. A finding in server code, and worse in code that ships to a browser or a mobile app, where anyone can extract it.

Whether a committed key is live sets the severity. If you cannot tell, report it as committed, unconfirmed whether live, rate it for the live case, and name who can confirm.

## When it is harmless

- **A key that is public by design**: map tiles, analytics, client-side SDK identifiers. Not a finding, though it is worth a line if the provider lets you restrict the key by domain or app and nobody has.
- **A value that is not a key at all**, such as a storage or cache key name that happens to contain digits.
- Tests, fixtures and examples that do not ship.

## What to do instead

For a secret key, rotate it at the provider, then load it from the environment or a secret manager. Deleting the line alone leaves the key in git history. Fail at startup when it is missing:

```js
const apiKey = process.env.PARTNER_API_KEY;
if (!apiKey) throw new Error('PARTNER_API_KEY is not set');
```

A secret key cannot be made safe in a browser or a mobile app. Move the calls that need it to a server.

## What the rule cannot see

- Values with fewer than three digits, however random they look.
- Values that contain a dot or other punctuation outside `+ / = _ -`, such as an API key in the form of a JWT (`eyJ...`).
- Names that do not end in `key`, such as `apiKeyId` or `apiSecret` (the second one is `HARD_KEY`'s).
- Unquoted values in YAML and `.env` files, and values inside XML elements, such as an Android string resource named `maps_api_key`.

## References

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [CWE-798: Use of Hard-coded Credentials](https://cwe.mitre.org/data/definitions/798.html)
