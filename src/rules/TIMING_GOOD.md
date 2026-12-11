---
title: crypto.timingSafeEqual and compare_digest: what to check
description: crypto.timingSafeEqual, hmac.compare_digest or hash_equals already in use: what such a hit tells you, and the mistakes still possible around the call.
languages: JavaScript, TypeScript, Python, PHP, Java, Kotlin, C#, Go, Ruby
related: SIG_COMPARE, SIGN, KEY_LITERAL, HMAC_WEAK, CSPRNG_GOOD
---

`TIMING_GOOD` marks the places where code compares secrets in constant time: `crypto.timingSafeEqual` in Node.js, `hmac.compare_digest` in Python, `hash_equals` in PHP, `MessageDigest.isEqual` in Java, `subtle.ConstantTimeCompare` and `hmac.Equal` in Go, `secure_compare` in Ruby, `CryptographicOperations.FixedTimeEquals` in .NET and Django's `constant_time_compare`. It also lists imports of the `tsscmp` and `safe-compare` packages. The rule's kind is `good`: a hit is not a lead to chase.

## What a hit tells you

- **The team knows the right call.** When the same repository also has `SIG_COMPARE` hits, the fix is usually a one-line change to a call that is already used elsewhere, and a report can say so.
- **Where signatures and tokens are checked.** The hits are a map of the code that verifies webhooks, callbacks, signed links and API keys. That code is worth reading end to end.

To leave these hits out of a scan, pass `--skip-rules TIMING_GOOD`. `--skip-rules '*_GOOD'` drops `CSPRNG_GOOD` as well.

## What to check

- **Every route uses it.** A helper with a constant-time compare does not mean that every handler calls the helper. Compare the hits with the webhook and callback routes.
- **The check cannot be skipped.** The handler should reject a request with no signature header, sign the raw request body and not a re-serialised object, and load the key from configuration rather than a literal. A constant-time compare of the wrong bytes protects nothing.
- **Lengths and types.** Node's `timingSafeEqual` throws when the two inputs differ in byte length, so the code needs a length check first, or a malformed header turns into an exception. Python's `compare_digest` needs two values of the same type: two ASCII strings or two bytes-like objects.
- **The surrounding code.** Node's documentation warns that `timingSafeEqual` does not make the code around it timing-safe. Read the lines before and after the call.
- **The name alone.** The pattern matches names such as `secure_compare` wherever they appear, so a project's own function with that name is listed too, even when it only does `a === b`. Check what it does.

## References

- [Node.js crypto: timingSafeEqual](https://nodejs.org/api/crypto.html)
- [Python hmac: compare_digest](https://docs.python.org/3/library/hmac.html)
