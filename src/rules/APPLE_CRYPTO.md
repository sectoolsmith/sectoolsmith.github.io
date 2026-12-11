---
title: CC_MD5, Insecure.MD5 and NSAllowsArbitraryLoads in Swift
description: CC_MD5, CryptoKit Insecure.SHA1, kCCOptionECBMode and NSAllowsArbitraryLoads in Swift and Objective-C: when a hit matters, when not, and the fix.
languages: Swift, Objective-C, XML
related: TLS_OFF, ECB, HASH_SHA1, HMAC_WEAK, CSPRNG_GOOD, KEY_LITERAL, STATIC_IV
cwe: CWE-327, CWE-328, CWE-295
---

`APPLE_CRYPTO` is the catch-all rule for Swift and Objective-C. It flags CommonCrypto's `CC_MD5(`, `CC_SHA1(`, `kCCAlgorithmDES`, `kCCAlgorithm3DES`, `kCCAlgorithmRC4`, `kCCOptionECBMode` and `kCCHmacAlgMD5` or `kCCHmacAlgSHA1`, CryptoKit's `Insecure.MD5` and `Insecure.SHA1`, the `NSAllowsArbitraryLoads` key in an `Info.plist`, and code that hands a server trust back as a credential: `URLCredential(trust:` in Swift and `credentialForTrust:` in Objective-C. The rule's kind is `review`: ask of each hit what it protects.

## When a hit is a finding

- **MD5 or SHA-1 on passwords**, or as a signature over content an attacker chooses. CryptoKit names these `Insecure` on purpose: Apple's documentation says they are not considered cryptographically secure.
- **DES, 3DES, RC4 or ECB** protecting data.
- **`NSAllowsArbitraryLoads` set to true for the whole app.** Apple's documentation says this disables App Transport Security for every domain not listed in the exceptions, which allows plain HTTP.
- **A trust callback that accepts any certificate**: it returns the credential without evaluating the trust, or after evaluation it ignores a failure. That is `TLS_OFF` in other words.

## When it is harmless

- `NSAllowsArbitraryLoads` followed by `<false/>`. The hit shows only the key, so read the value on the next line, and check whether an exception is scoped to one domain.
- `NSAllowsArbitraryLoads` set to true next to `NSAllowsArbitraryLoadsInWebContent`, `NSAllowsArbitraryLoadsForMedia` or `NSAllowsLocalNetworking`. Apple's documentation says the key is then ignored on iOS 10 and macOS 10.12 and later, so it matters only for older systems.
- A trust callback that evaluates the trust with `SecTrustEvaluateWithError`, or compares the server's certificate or public key with a pinned copy, before it calls `URLCredential(trust:)`.
- MD5 or SHA-1 for a cache key, or because an older service requires it. Report the second case as forced by a third party.

## What to do instead

Use CryptoKit's SHA-256, HMAC and AES-GCM. When no nonce is passed, `AES.GCM.seal` makes a random one and adds an authentication tag, which `open` checks:

```swift
let digest = SHA256.hash(data: data)
let mac = HMAC<SHA256>.authenticationCode(for: data, using: macKey)
let sealed = try AES.GCM.seal(data, using: encKey)
let opened = try AES.GCM.open(sealed, using: encKey)
```

Use a separate key for each purpose.

For transport, remove `NSAllowsArbitraryLoads` or set it to false, and add a narrow exception for the one domain that needs it. In a trust callback, accept the credential only when `SecTrustEvaluateWithError` returns true or the pinned key matches. Data stored under the old cipher or hash needs a migration: read both for a period, write only the new one, then remove the old.

## What the rule cannot see

- `NSAllowsArbitraryLoadsInWebContent` and `NSExceptionAllowsInsecureHTTPLoads` are not matched. Read the whole `NSAppTransportSecurity` dictionary when the app has one.
- `CCCrypt` with `kCCAlgorithmAES` fires no rule. Read its options and its IV argument by hand: without `kCCOptionECBMode` it runs CBC, which needs a fresh IV per message and a MAC. CommonCrypto's header says a `NULL` IV argument in CBC mode means an all-zero IV.

## References

- [Insecure, CryptoKit documentation](https://developer.apple.com/documentation/cryptokit/insecure)
- [NSAllowsArbitraryLoads, Apple Developer Documentation](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsallowsarbitraryloads)
- [AES.GCM.seal, CryptoKit documentation](https://developer.apple.com/documentation/cryptokit/aes/gcm/seal(_:using:nonce:))
- [CommonCryptor.h, Apple open source](https://github.com/apple-oss-distributions/CommonCrypto/blob/main/include/CommonCryptor.h)
