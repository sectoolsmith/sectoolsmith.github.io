---
title: jwt.decode vs jwt.verify: JWT reads that skip the signature
description: jwt.decode reads a JSON Web Token without checking its signature. When that is an authentication bypass, when it is harmless, and how to use jwt.verify.
languages: JavaScript, TypeScript, Python, Go, C#, Java
related: JWT_VERIFY, JWT_IGNORE_EXP, JWT_NONE, JWT_ALG, JWT_SIGN
cwe: CWE-347
---

`JWT_DECODE` lists the places where a JSON Web Token is read rather than verified: `jwt.decode(` in Node.js and java-jwt, the `jwtDecode(` and `decodeJwt(` helpers, `ParseUnverified(` in Go, `ReadJwtToken(` in .NET, `get_unverified_claims(` and `get_unverified_header(` in Python, and `.parseClaimsJwt(` in Java. Decoding a token only undoes the base64url encoding, so anyone can write a token with any claims and a decode call will hand them back. The rule's kind is `review`: reading claims is fine when something else has already verified the token. Ask of each hit whether this decode is the only thing between the request and a decision.

What `decode` means depends on the library. In `jsonwebtoken` (Node) and java-jwt it skips verification. In PyJWT it verifies unless its `options` switch that off, so read the arguments. In firebase/php-jwt it always verifies.

## When a hit is a finding

- The decoded claims decide who the user is, what role they have or which tenant they belong to, and nothing earlier in the request verified the token. That is authentication bypass, and Critical.
- A `verify` call exists, but its error is swallowed or its result is ignored, and the code reads the claims with `decode` instead.
- The decoded header picks the algorithm, as in `algorithms: [decoded.header.alg]`, or its `kid`, `jku` or `x5u` value is used as a file path, in a database query or as a URL to fetch. RFC 8725 says a library must use only the algorithms its caller names, and warns about a `kid` that reaches a query unvalidated and a `jku` or `x5u` URL that is followed blindly.

## When it is harmless

- The token was verified earlier in the same request, by middleware or an API gateway, and the decode only reads a claim. If only a comment says so, rate the code as it stands and ask the owner.
- Client code that decodes a token purely for display, such as showing a name.
- Reading `kid` from the header before verifying, to look the key up in a fixed set of trusted keys, is normal.
- PyJWT's `jwt.decode(token, key, algorithms=[...])` is the verifying call. Check that its `options` do not switch verification off, which fires `JWT_IGNORE_EXP`.

## What to do instead

Verify the token, with an explicit algorithm list, and read the claims from the result. In Node.js with `jsonwebtoken`:

```js
const claims = jwt.verify(token, process.env.JWT_PUBLIC_KEY, {
  algorithms: ['RS256'],
  audience: 'orders-api',
});
```

In Python with PyJWT, pass the key and the list to `decode`:

```python
claims = jwt.decode(token, public_key, algorithms=["RS256"], audience="orders-api")
```

## What the rule cannot see

- **Hand-written decoding**, such as `JSON.parse(Buffer.from(token.split('.')[1], 'base64url'))`, does not match.
- **firebase/php-jwt.** Its `JWT::decode` is not matched. That call verifies the signature, so a PHP repository may show no hits here at all.
- **Verifying calls named decode.** PyJWT's verifying `jwt.decode` fires too, so a Python repository shows more hits than it has problems.

## References

- [jsonwebtoken README](https://github.com/auth0/node-jsonwebtoken/blob/master/README.md)
- [PyJWT usage examples](https://pyjwt.readthedocs.io/en/stable/usage.html)
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
