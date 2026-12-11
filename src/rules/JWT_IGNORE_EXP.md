---
title: ignoreExpiration: true and verify_signature False in JWTs
description: ignoreExpiration: true, verify_signature False or ValidateLifetime = false: when switching off JWT checks is a finding, when it is harmless, and the fix.
languages: JavaScript, TypeScript, Python, C#
related: JWT_VERIFY, JWT_DECODE, JWT_NONE, JWT_SIGN, TLS_OFF
cwe: CWE-347
---

`JWT_IGNORE_EXP` flags options that switch off part of JSON Web Token validation: `ignoreExpiration: true` and `ignoreNotBefore: true` in `jsonwebtoken`, `verify_signature` or `verify_exp` set to `False` in PyJWT options, `verify=False` on a line that mentions `jwt`, and .NET's `ValidateLifetime`, `RequireExpirationTime`, `RequireSignedTokens` or `ValidateIssuerSigningKey` set to `false`. With the signature check off, the claims are whatever the sender wrote. With the expiry check off, a leaked token keeps working. The rule's kind is `weak`. These options are sometimes right and often not, so read the flow around each hit.

## When a hit is a finding

- **The signature check is off and the claims drive a decision**: who the user is, what role they have, which tenant they belong to. That is the same as reading the token with `decode`, and Critical when it guards authentication.
- `RequireSignedTokens = false` lets an unsigned token through a .NET validator.
- **Expiry is off on the normal path** for access tokens, so a stolen token never stops working.

## When it is harmless

- A refresh flow that checks the signature and then applies its own expiry rule, for example accepting an access token that expired a short while ago in exchange for a new one. Confirm that the signature is still verified and that the replacement rule has a limit.
- Tests and fixtures that build expired tokens on purpose.
- An HTTP call that happens to have `jwt` on the same line, such as `requests.get(base + "/jwt/keys", verify=False)`. That is a certificate problem, and `TLS_OFF` fires on it too.

## What to do instead

Remove the option and let the library check expiry, which it does by default. That check runs only when the token carries an `exp` claim, so require the claim as well. For clock differences between servers, allow a few seconds of leeway instead of switching the check off. In Node.js with `jsonwebtoken`, which has no option that requires the claim:

```js
const claims = jwt.verify(token, process.env.JWT_PUBLIC_KEY, {
  algorithms: ['RS256'],
  clockTolerance: 30,
});
if (typeof claims.exp !== 'number') throw new Error('token has no expiry');
```

In PyJWT, replace the `options` override with `options={"require": ["exp"]}` and pass `leeway=` to `jwt.decode` if you need it. In .NET, set `ValidateLifetime`, `RequireExpirationTime` and `RequireSignedTokens` back to `true`, their defaults; `RequireExpirationTime` is the setting that demands the claim. `ValidateIssuerSigningKey` is `false` by default and does not switch the signature check off. Set it to `true` when the token can carry its own key, such as an X509 certificate.

## What the rule cannot see

- **Other claims switched off.** `verify_aud: False` and `ValidateAudience = false` are not matched. When several services share a key, a missing audience check lets a token meant for one be used at another.
- **A long lifetime.** A token issued with an expiry far in the future passes every check. Look at the `JWT_SIGN` hits for that.
- **A value held in a variable.** `ignoreExpiration: allowExpired` is not matched, because the rule looks for the literal `true` or `false`.

## References

- [jsonwebtoken README](https://github.com/auth0/node-jsonwebtoken/blob/master/README.md)
- [PyJWT usage examples](https://pyjwt.readthedocs.io/en/stable/usage.html)
- [TokenValidationParameters class (.NET)](https://learn.microsoft.com/en-us/dotnet/api/microsoft.identitymodel.tokens.tokenvalidationparameters)
