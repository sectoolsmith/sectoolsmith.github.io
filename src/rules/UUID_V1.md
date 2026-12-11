---
title: uuid.v1() as a reset token or secret link: is it guessable?
description: uuid.v1() holds a timestamp and a node ID. When a version 1 UUID used as a token or link is a finding, when it is a harmless database key, and the fix.
languages: JavaScript, TypeScript
related: MATH_RANDOM, RANDOM_LIB, DATE_TOKEN, CSPRNG_GOOD, CRYPTO_FN
cwe: CWE-340
---

`UUID_V1` finds version 1 UUIDs from the `uuid` package: calls such as `uuid.v1()` and `uuidv1()`, imports such as `const { v1: uuidv1 } = require('uuid')` or `import { v1 as uuid } from 'uuid'`, and the old `uuid/v1` path. RFC 9562 defines a v1 UUID as a 60-bit timestamp, a clock sequence and a node field, which is a MAC address or a random value. Most of it is structure, not chance, so someone who has seen one v1 UUID can predict its neighbours.

The rule's kind is `review`. A v1 UUID is a sound unique ID. The question for each hit is whether the value is also a secret, or whether someone gains by guessing it.

## When a hit is a finding

- The UUID is used as a secret: a password-reset or verification token, a session ID, an API key, an invite link.
- It names a file or URL that is the only protection on a resource, the "unguessable link".
- It is an ID that doubles as authorisation, where knowing the ID is enough to read the record.

RFC 9562 is explicit here: implementations should not assume that UUIDs are hard to guess, and must not use them as security capabilities, identifiers whose mere possession grants access.

## When it is harmless

- A primary key, an order number or a correlation ID, where every read is still checked against the user. Time ordering is often the reason v1 was chosen.
- Tests, fixtures and seed data.

## What to do instead

Keep UUIDs for IDs, and take secrets from random bytes:

```js
const { randomUUID, randomBytes } = require('node:crypto');

const orderId = randomUUID();                             // random v4 ID
const resetToken = randomBytes(32).toString('base64url'); // secret value
```

Records keep the IDs they already have. When a v1 value served as a token, accept the tokens already issued until they expire, issue only the new kind, then remove the old path.

## What the rule cannot see

- Python's `uuid.uuid1()` is not matched.
- A renamed import such as `import { v1 as makeId } from 'uuid'` is not matched, and neither are the later calls to `makeId()`.
- The time-based v6 (`uuid.v6()`) is not matched. If one is used as a token, ask the same question.
- It matches a bare `v1` after a brace or comma and before a colon, comma or closing brace. API version maps such as `{ v1: '/api/v1' }`, destructuring such as `const { v1 } = versions` and argument lists such as `call(a, v1, b)` show up too.

## References

- [RFC 9562: Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html)
- [uuid package documentation](https://github.com/uuidjs/uuid)
- [CWE-340: Generation of Predictable Numbers or Identifiers](https://cwe.mitre.org/data/definitions/340.html)
