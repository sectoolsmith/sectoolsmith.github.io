---
title: MessageDigest.getInstance("MD5"), new Random(): Java and C#
description: MessageDigest.getInstance("MD5"), Cipher.getInstance("AES"), java.util.Random and trust-all TLS in Java, Kotlin and C#: when a hit is a finding, and the fix.
languages: Java, Kotlin, C#, XML
related: TLS_OFF, TLS_OLD, KDF, SIG_ALG_WEAK, ECB, CSPRNG_GOOD, KEY_LITERAL
cwe: CWE-327, CWE-328, CWE-338, CWE-295
---

`JAVA_DOTNET_CRYPTO` is the catch-all rule for the JVM and .NET. It flags `MessageDigest.getInstance("MD5")` and `"SHA-1"`, `Cipher.getInstance` with DES, DESede, RC4, Blowfish, an ECB mode or plain `"AES"`, `PBEWithMD5And...`, `java.util.Random`, `ThreadLocalRandom`, `RandomStringUtils`, trust-all trust managers and hostname verifiers, old `SSLContext` versions, and on the .NET side `MD5.Create()`, `SHA1.Create()`, `CipherMode.ECB`, `System.Random`, `ServerCertificateValidationCallback`, `SecurityProtocolType.Tls` and the ASP.NET `<machineKey>` algorithms. The rule's kind is `review`: read each hit against the matching rule group and ask what it protects.

## When a hit is a finding

- **An MD5 or SHA-1 digest on passwords, or as a signature over input an attacker chooses.** `MessageDigest.getInstance("SHA")` is SHA-1 under its old name.
- **`Cipher.getInstance("AES")` with no mode.** With the default provider that means ECB, so equal blocks give equal ciphertext. DES, 3DES, RC4 and Blowfish are legacy.
- **`java.util.Random`, `ThreadLocalRandom`, `System.Random` or `RandomStringUtils` before Commons Lang 3.15.0 making a secret**: an OTP, a reset token, an API key, a voucher code. None of these is a CSPRNG. From 3.15.0 the static `RandomStringUtils` methods use `SecureRandom`, and from 3.16.0 so does `secure()`, but `insecure()` does not. The rule lists every form, so check the library version in the lock file and the method called.
- **Trust that accepts anything.** A trust-all `X509TrustManager`, a `hostnameVerifier` that returns true and `ServerCertificateValidationCallback` returning true are `TLS_OFF` in other words.
- **`<machineKey validation="SHA1" decryption="3DES">`**, which sets the algorithms that protect view state and forms tickets.

## When it is harmless

- An `X509TrustManager` that pins a certificate or loads a custom CA. Read the implementation.
- `Random` for jitter, sampling, shuffling a list for display or test data.
- MD5 or SHA-1 as a cache key or checksum with no adversary, or HMAC-SHA1 that a provider dictates.
- `"SHA1PRNG"` is a `SecureRandom` algorithm. Check only that nothing calls `setSeed` with a fixed value before the first use: the Java documentation says the generator then does not seed itself.

## What to do instead

In Java, `SecureRandom` for secrets, SHA-256 for digests and AES-GCM with a fresh IV per message:

```java
SecureRandom random = new SecureRandom();
byte[] token = new byte[32];
random.nextBytes(token);

byte[] digest = MessageDigest.getInstance("SHA-256").digest(data);

byte[] iv = new byte[12];
random.nextBytes(iv);
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.ENCRYPT_MODE, key, new GCMParameterSpec(128, iv));
byte[] ciphertext = cipher.doFinal(data);
```

In C#, use `RandomNumberGenerator.GetInt32` and `RandomNumberGenerator.GetBytes`. Re-encrypting stored data needs a migration: read both formats for a period, write only the new one, then remove the old.

## What the rule cannot see

- **`ServerCertificateCustomValidationCallback = (m, c, ch, e) => true`** on an `HttpClientHandler` fires no rule. Only the named `DangerousAcceptAnyServerCertificateValidator` is listed. Search for the property by hand.
- Kotlin's trailing-lambda form `hostnameVerifier { _, _ -> true }` fires no rule, because the pattern needs a parenthesis after the name. Search for `hostnameVerifier {` by hand.
- `HttpsURLConnection.setDefaultHostnameVerifier((h, s) -> true)`, which switches the check off for every `HttpsURLConnection` created afterwards, fires no rule either. The `setHostnameVerifier(` form is matched.
- Kotlin creates the generator without `new`: `java.util.Random()` and `Random()` fire no rule, and neither does `rng.nextInt(...)` on the instance. Search for `Random(` by hand.
- An algorithm in a variable, as in `MessageDigest.getInstance(algo)`, and `AES/CBC` without a MAC.
- `new Random(` also matches JavaScript PRNG libraries, and `Random.nextInt` matches Kotlin's `kotlin.random.Random`. Judge those under randomness.

## References

- [SecureRandom, Java SE API documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html)
- [HttpsURLConnection, Java SE API documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/HttpsURLConnection.html)
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html)
- [System.Random, .NET API documentation](https://learn.microsoft.com/en-us/dotnet/api/system.random)
- [RandomStringUtils, Apache Commons Lang API documentation](https://commons.apache.org/proper/commons-lang/apidocs/org/apache/commons/lang3/RandomStringUtils.html)
