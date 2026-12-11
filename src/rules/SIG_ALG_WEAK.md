---
title: SHA1withRSA, RSA-SHA1, HMAC-SHA1: SHA-1 and MD5 signatures
description: SHA1withRSA, RSA-SHA1, HMAC-SHA1 or rsa-sha1 in code and config: when a SHA-1 or MD5 signature is a finding, when a peer forces it, and the SHA-256 fix.
languages: Any
related: SIGN, HMAC_WEAK, HASH_NAME, HASH_SHA1, KEY_SIZE
cwe: CWE-327
---

`SIG_ALG_WEAK` finds signature and MAC algorithms built on SHA-1 or MD5 wherever they are named: `RSA-SHA1` in Node's `createSign`, `SHA1withRSA` and `HmacSHA1` in Java, Go's `x509.SHA1WithRSA`, .NET's `HMACSHA1`, `HMAC-SHA1` in OAuth 1.0a, the XML-DSig URI ending in `#rsa-sha1`, DKIM `rsa-sha1`, and SAML settings such as `signatureAlgorithm: 'sha1'`. The rule's kind is `weak`. Ask of each hit: does an attacker influence what is signed, and who chose the algorithm?

## When a hit is a finding

- **A SHA-1 or MD5 signature over content an attacker can influence**: a document, a certificate, a licence file. Collisions are practical for MD5 and demonstrated for SHA-1, so an attacker who prepares two inputs with the same hash can get one signed and present the other.
- **HMAC-SHA1 or HMAC-MD5.** HMAC does not rely on collision resistance, so these are not broken the way the bare hashes are. Rate them Low unless the key is also weak, and check whether a provider requires them.

## When it is harmless

- **The peer dictates it**: an identity provider, a payment or logistics API, OAuth 1.0a. Report those under forced by a third party, with the provider named, and check whether the peer already supports SHA-256, which makes the fix a configuration change. Then check that the team has not added a weak comparison or a hardcoded key of its own.
- **Deny-lists, comments and migration code** that name the algorithm to move away from it. A list such as `['RSA-SHA1', 'RSA-MD5']` matches too.

## What to do instead

Use SHA-256: `crypto.createSign('sha256')` in Node.js, `Signature.getInstance("SHA256withRSA")` and `Mac.getInstance("HmacSHA256")` in Java, and in XML-DSig the signature method below. For SAML and similar settings, change the value to SHA-256; `signatureAlgorithm: 'sha256'` is not flagged.

```xml
<SignatureMethod Algorithm="http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"/>
```

A signature algorithm is part of a wire format, so the change is a migration: make verifiers accept both algorithms for a period, switch the signers to SHA-256, then stop accepting SHA-1.

## What the rule cannot see

- A bare digest name in a signing call, as in `crypto.createSign('sha1')`. Of the rules that judge it, only `HASH_NAME` flags that line. `SIGN` lists it as a signing call.
- PHP's `OPENSSL_ALGO_SHA1` and an XML-DSig `DigestMethod` ending in `#sha1`, which fire no rule. .NET's `HashAlgorithmName.SHA1` is listed under `JAVA_DOTNET_CRYPTO`.
- Java's `Signature.getInstance("ECDSA")`, which Java's documentation describes as an ambiguous name for `SHA1withECDSA`.
- Python's `hmac.new(key, msg, hashlib.sha1)`, which `PY_HASH` flags instead.

## References

- [RFC 6931: Additional XML Security Uniform Resource Identifiers](https://www.rfc-editor.org/rfc/rfc6931.html)
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html)
- [Node.js crypto module](https://nodejs.org/api/crypto.html)
