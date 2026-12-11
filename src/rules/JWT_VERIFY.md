---
title: jwt.verify: four things to check at every JWT verification
description: jwt.verify and jose's jwtVerify check a JSON Web Token. When such a call is still weak, when it is fine, and the allow-list, key and claims that fix it.
languages: JavaScript, TypeScript, Java
related: JWT_DECODE, JWT_ALG, JWT_NONE, JWT_IGNORE_EXP, JWT_SIGN, KEY_LITERAL, SECRET_DEFAULT
cwe: CWE-347
---

`JWT_VERIFY` lists the calls that verify a JSON Web Token: `jwt.verify(` from the `jsonwebtoken` package, `jwtVerify` from `jose`, and any `.verify(` on a name that contains `jwt`, such as `authJwt.verify(`. The rule's kind is `inventory`, so a hit is not a problem in itself. It shows where tokens are checked, so that you can read how well.

## What to check

At every hit, four things:

1. **An algorithm allow-list is passed**, for example `algorithms: ['RS256']`. Without one, older versions of some libraries accept whatever algorithm the token's own header names. That opens the door to `none`, and to the confusion attack in which an RSA public key is used as an HMAC secret. The library version in the lock file tells you which behaviour applies.
2. **Where the key comes from**: configuration or a key service, a literal in the source (then `KEY_LITERAL` fires too), or an environment variable with a literal fallback (`SECRET_DEFAULT`).
3. **The result is used.** A `verify` whose error is swallowed, or whose output is ignored while the code reads the claims with `decode`, verifies nothing.
4. **The claims that matter are checked**: expiry, plus issuer and audience when several services share a key.

```js
const claims = jwt.verify(token, publicKey, {
  algorithms: ['RS256'],
  issuer: 'https://accounts.example',
  audience: 'orders-api',
});
```

## What to do instead

Nothing, when all four checks pass. Otherwise pass the exact algorithm list, load the key from the environment or a secret manager and fail at startup when it is missing, and check expiry, issuer and audience.

## What the rule cannot see

- **A route with no verification at all.** The rule lists the checks that exist, not the ones that are missing. Compare the hits with the routes that need a login.
- **Verification in another layer.** A gateway or a shared library may verify the token before this code runs. If only a comment says so, rate the code as it stands and ask the owner.
- **Python and PHP.** In PyJWT the verifying call is named `decode`, so those calls show up under `JWT_DECODE`. firebase/php-jwt's `JWT::decode` also verifies, but no rule matches it, so a PHP repository may show no verify hits at all.
- **Java.** java-jwt's `verifier.verify(token)` and jjwt's `parseClaimsJws` and `parseSignedClaims` are not matched, so in a Java repository search for those calls directly.

## References

- [jsonwebtoken README](https://github.com/auth0/node-jsonwebtoken/blob/master/README.md)
- [jose: jwtVerify](https://github.com/panva/jose/blob/main/docs/jwt/verify/functions/jwtVerify.md)
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
