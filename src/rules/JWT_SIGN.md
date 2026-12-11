---
title: jwt.sign: expiry, algorithm and key of every JWT you issue
description: jwt.sign and jose's SignJWT mint the tokens your services trust. When a call is weak or fine: expiry, algorithm, key source, payload, and a safe example.
languages: JavaScript, TypeScript
related: JWT_VERIFY, JWT_ALG, KEY_LITERAL, SECRET_DEFAULT, JWT_IGNORE_EXP, JWT_NONE
---

`JWT_SIGN` lists the calls that mint JSON Web Tokens: `jwt.sign(` from the `jsonwebtoken` package, any `.sign(` on a name that contains `jwt`, and `new SignJWT` from `jose`. The rule's kind is `inventory`, so a hit is not a problem in itself. It shows where the tokens your services trust are made, which is where their lifetime, algorithm and key are decided.

## What to check

1. **Tokens expire.** In `jsonwebtoken` that is the `expiresIn` option, in `jose` it is `setExpirationTime`. A token without an `exp` claim carries no end date, so a leaked one keeps working until the key changes.
2. **The algorithm suits the trust model.** With an HMAC algorithm (`HS256` and friends) every service that verifies holds the same secret, so any of them can mint tokens for all of them. With `RS256`, `PS256` or `ES256` only the issuer holds the private key and the others get the public key. When no `algorithm` option is given, `jsonwebtoken` signs with `HS256`.
3. **Where the key comes from.** A string literal in the call also fires `KEY_LITERAL`, and an environment variable with a literal fallback fires `SECRET_DEFAULT`. A literal key lets anyone with the source mint tokens, and a literal fallback does the same whenever the variable is unset.
4. **Nothing sensitive is in the payload.** A signed token is encoded, not encrypted. Whoever holds the token can read every claim in it, so leave out personal data and internal details the client does not need.

A signing call that covers all four, with the key loaded from the environment:

```js
const privateKey = process.env.JWT_PRIVATE_KEY;
const token = jwt.sign({ sub: user.id }, privateKey, {
  algorithm: 'ES256',
  expiresIn: '15m',
  issuer: 'https://accounts.example',
  audience: 'orders-api',
});
```

Changing the algorithm or the key changes what verifiers must accept. Roll it out as a migration: verifiers accept the old and the new form for a period, issuers sign only the new one, then the old one is removed.

## What the rule cannot see

- **Other languages.** PyJWT's `jwt.encode(` and java-jwt's `JWT.create()...sign(` are not matched, and neither is `new jose.SignJWT` written with a namespace.
- **What the helper does.** A project's own `jwtUtil.sign(user)` matches by name. Open it and check the four points inside.
- **Token lifetime set elsewhere.** An `exp` claim built into the payload by hand does the same job as `expiresIn`, so read the payload before you report a missing expiry.

## References

- [jsonwebtoken README](https://github.com/auth0/node-jsonwebtoken/blob/master/README.md)
- [jose: SignJWT](https://github.com/panva/jose/blob/main/docs/jwt/sign/classes/SignJWT.md)
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
