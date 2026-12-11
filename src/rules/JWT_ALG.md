---
title: algorithms: ['RS256'] and other JWT algorithm settings
description: algorithms: ['RS256'], algorithm: 'HS256' or a JWT_ALGORITHM setting: when a JWT algorithm list is a risk, when it is fine, and how to match it to the key.
languages: JavaScript, TypeScript, Python, YAML, Config files
related: JWT_VERIFY, JWT_NONE, JWT_SIGN, JWT_DECODE, RSA, KEY_SIZE
---

`JWT_ALG` lists the places where a JSON Web Token algorithm is named: an allow-list such as `algorithms: ['RS256']` passed to a verify call, an `algorithm: 'HS256'` option on a sign call, an `alg: '...'` field in a header object, and a `JWT_ALGORITHM` setting. The rule's kind is `inventory`, so a hit is not a problem in itself. It shows which algorithms the code signs with and accepts, so that you can check them against the keys and the callers.

## What to check

- **Each verify call has a short, explicit list.** Without one, older versions of some libraries accept whatever algorithm the token's header names, which lets in `none` and the confusion attack where an RSA public key is used as an HMAC secret. The library version in the lock file says which behaviour applies. Current `jsonwebtoken` picks a default list from the type of key when no `algorithms` option is given.
- **The list matches the key.** An RSA key goes with `RS*` or `PS*`, an EC key with `ES*`, a shared secret with `HS*`. A list that mixes HMAC and public-key algorithms for the same key is the opening for the confusion attack.
- **`none` is not in it.** If it is, `JWT_NONE` usually fires on the same line.
- **The sign side suits the trust model.** An HMAC algorithm means every verifier holds the signing secret and can mint tokens. See `JWT_SIGN`.
- **A setting in config is used.** For a `JWT_ALGORITHM` constant or an `algorithm:` key in YAML, find the call that reads it and judge that call.
- **Record the public-key algorithms.** `RS*`, `PS*` and `ES*` depend on RSA or elliptic curves. They are sound today, and these hits belong in the inventory for a post-quantum plan, as planning input and not as findings.

## What the rule cannot see

- **A verify call with no list at all.** Nothing is named, so nothing fires. Compare the `JWT_VERIFY` hits with these.
- **Python keyword arguments.** PyJWT's `algorithms=["RS256"]` is not matched; only a `JWT_ALGORITHM` name is. Go's `jwt.WithValidMethods(...)` and .NET's `ValidAlgorithms` are not matched either.
- **Algorithms that are not for JWTs.** Any `algorithm:` key matches, so a hash setting such as `{ algorithm: 'sha256' }` shows up too.

## References

- [jsonwebtoken README](https://github.com/auth0/node-jsonwebtoken/blob/master/README.md)
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
