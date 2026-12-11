---
title: random.choice() and randint() for tokens in Python
description: random.choice(), randint() and random.random() in Python are not for secrets. When a hit makes a token or OTP, when it is harmless, and the secrets fix.
languages: Python
related: CSPRNG_GOOD, MATH_RANDOM, RAND_CALL, DATE_TOKEN, PY_CRYPTO, CRYPTO_FN
cwe: CWE-338
---

`PY_RANDOM` finds calls to the module-level functions of Python's `random` module: `random.random()`, `randint`, `randrange`, `random.choice()`, `choices`, `sample`, `shuffle` and `getrandbits`. Python's documentation says these generators should not be used for security purposes: the underlying Mersenne Twister is completely deterministic, and the documentation points to the `secrets` module for anything secret.

The rule's kind is `review`, and most hits are harmless. The question for each hit is whether the value is a secret, or whether someone gains by predicting it.

## When a hit is a finding

- The value becomes an OTP, a verification or reset code, a session or CSRF token, an API key, a temporary password, or an invite, voucher or gift-card code with money value. A typical line is `''.join(random.choices(chars, k=32))`.
- It names a file or URL that is the only protection on a resource.
- It decides a shuffle or a draw with money or fairness at stake.

A short code is a second weakness on top of the generator. Six digits from a perfect generator still fall to guessing when nothing limits attempts, so check for an attempt limit and an expiry too.

## When it is harmless

- Jitter and backoff, sampling, A/B bucketing, picking a server, shuffling training data.
- Test data and simulations, often with a fixed `random.seed()` on purpose.

## What to do instead

The `secrets` module has the same kinds of call, backed by a secure generator:

```python
import secrets
import string

otp = f"{secrets.randbelow(1_000_000):06d}"
token = secrets.token_urlsafe(32)
alphabet = string.ascii_letters + string.digits
password = "".join(secrets.choice(alphabet) for _ in range(16))
```

`secrets.randbelow(n)` returns an integer from 0 up to, but not including, `n`. If the same repository already has `CSPRNG_GOOD` hits, the team knows the right call and the fix is usually one line.

## What the rule cannot see

- Functions imported by name or through an alias: after `from random import randint` or `import random as rnd`, `randint(0, 9)` and `rnd.randint(0, 9)` are missed.
- Other functions of the module, such as `random.uniform()` and `random.randbytes()`. The documentation also warns against `randbytes()` for security tokens.
- Calls on an instance, such as `random.Random(5).randint(1, 9)`.

`random.SystemRandom()` is not matched by this rule; `CSPRNG_GOOD` lists it. NumPy's `np.random` is left out on purpose.

## References

- [Python documentation: random](https://docs.python.org/3/library/random.html)
- [Python documentation: secrets](https://docs.python.org/3/library/secrets.html)
- [CWE-338: Use of Cryptographically Weak PRNG](https://cwe.mitre.org/data/definitions/338.html)
