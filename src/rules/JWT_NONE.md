---
title: alg: 'none' in a JWT allow-list: unsigned tokens accepted
description: algorithms: ['none'] or alg: 'none' lets a verifier trust unsigned JSON Web Tokens. When a hit is Critical, when the string is unrelated, and the fix.
languages: JavaScript, TypeScript, Python
related: JWT_ALG, JWT_VERIFY, JWT_DECODE, JWT_IGNORE_EXP, JWT_SIGN
cwe: CWE-347
---

`JWT_NONE` flags the string `'none'` where a JSON Web Token algorithm is set or accepted: `algorithms: ['none']`, `alg: 'none'`, or `algorithms=["none"]` in Python. `none` is the algorithm name for an unsecured token, one that carries no signature at all. A verifier that accepts it will take a token that anyone wrote, with any user, role and expiry they chose. RFC 7518 says implementations must not accept unsecured tokens by default. The rule's kind is `weak`, but it also matches unrelated `'none'` strings, so first confirm that the hit is a JWT algorithm setting.

## When a hit is a finding

- `'none'` is in the allow-list of a verify or decode call, and the token drives authentication: who the user is, what role they have, which tenant they belong to. That is Critical, because no key is needed to forge a token.
- The service issues tokens with `alg: 'none'`. Every verifier of those tokens then has to accept unsigned tokens too.

## When it is harmless

- The `'none'` is not a JWT algorithm: a list of CSS values such as `['none']`, or an option list in a form or a config file. The rule fires on any `'none'` at the end of an array.
- A test that sends an unsigned token and expects it to be rejected. Confirm the file is a test and is not shipped.

## What to do instead

Pass the exact algorithms your issuer uses, and nothing else. In Node.js with `jsonwebtoken`:

```js
const claims = jwt.verify(token, process.env.JWT_PUBLIC_KEY, { algorithms: ['RS256'] });
```

In Python with PyJWT:

```python
claims = jwt.decode(token, public_key, algorithms=["RS256"])
```

If the service also issues unsigned tokens, move the issuer to a signed algorithm first, then remove `none` from every verifier as soon as you can. While `none` is accepted, anyone can forge a token with any expiry, so the gap is the Critical hole itself and token lifetimes do not shorten it. The simplest way out is to remove `none` everywhere at once and make users sign in again.

## What the rule cannot see

- **A verify call with no allow-list.** Older versions of some libraries accept whatever algorithm the token's header names, `none` included, and nothing on the line says so. Check the `JWT_VERIFY` hits and the library version in the lock file.
- **`'none'` in the middle of a list.** `algorithms: ['RS256', 'none', 'HS256']` does not match. The rule sees `none` only first in a list or last before the closing bracket.
- **Checks that reject `none`.** A guard such as `if (header.alg === 'none')` is not matched.

## References

- [RFC 7518, section 3.6: Using the algorithm none](https://www.rfc-editor.org/rfc/rfc7518.html)
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [jsonwebtoken README](https://github.com/auth0/node-jsonwebtoken/blob/master/README.md)
