---
title: crypto.randomBytes, secrets, SecureRandom: already secure?
description: Code that already calls crypto.randomBytes, secrets or SecureRandom. What such a hit tells you, and what to check: token size, seeding and what happens next.
languages: JavaScript, TypeScript, Python, Java, Kotlin, Go, PHP, Ruby, Swift, Objective-C, C#
related: MATH_RANDOM, PY_RANDOM, RAND_CALL, RANDOM_LIB, PSEUDO_RANDOM, DATE_TOKEN
---

`CSPRNG_GOOD` marks the places where code already uses a cryptographically secure random generator: `crypto.randomBytes`, `randomInt`, `randomUUID` and `getRandomValues` in JavaScript, `secrets` and `os.urandom` in Python, `SecureRandom` in Java and Ruby, `crypto/rand` in Go, `random_bytes` and `random_int` in PHP, `SecRandomCopyBytes` on Apple platforms and `RandomNumberGenerator` in .NET. The rule's kind is `good`: a hit is not a lead to chase.

## What a hit tells you

- **The team knows the right call.** When the same repository also has `MATH_RANDOM`, `PY_RANDOM` or `RAND_CALL` hits on tokens or codes, the fix is usually a one-line change to a call that is already used elsewhere, and a report can say so.
- **Where secrets are made.** The hits are a map of the code that creates tokens, keys, salts and nonces. That code is worth reading end to end.

To leave these hits out of a scan, pass `--skip-rules CSPRNG_GOOD`. `--skip-rules '*_GOOD'` drops `TIMING_GOOD` as well.

## What to check

- **Enough bytes.** A token from `randomBytes(4)` comes from the right generator and is still guessable. A common choice for a token that stands on its own is 16 bytes (128 bits) or more.
- **What happens to the value next.** Reducing random bytes with `%` to get digits makes some values more likely than others. `crypto.randomInt` in Node.js and `secrets.randbelow` in Python give a uniform number in a range without that step.
- **A fixed seed.** In Java, `SecureRandom.getInstance("SHA1PRNG")` followed by `setSeed(...)` before the first use gives the same bytes on every run, and the `setSeed` line fires no rule. A seed from a constant, the clock or a user ID makes the output predictable. Use `new SecureRandom()` and do not seed it.
- **The name alone.** The pattern matches names such as `SecureRandom` and `randomBytes(` wherever they appear, so a project's own function with one of these names is listed too. Check what it calls.

## References

- [Node.js crypto module documentation](https://nodejs.org/api/crypto.html)
- [Python documentation: secrets](https://docs.python.org/3/library/secrets.html)
