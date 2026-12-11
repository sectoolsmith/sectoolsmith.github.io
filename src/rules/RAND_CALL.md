---
title: rand() and srand() for OTPs and tokens in PHP, Ruby and C
description: PHP rand(), Ruby rand and C srand(time(NULL)) are not secure generators. When a rand() call that makes an OTP or token is a finding, and the fix.
languages: PHP, Ruby, C, Perl, SQL
related: PHP_CRYPTO, RUBY_CRYPTO, CSPRNG_GOOD, DATE_TOKEN, MATH_RANDOM, PY_RANDOM
cwe: CWE-338
---

`RAND_CALL` finds bare calls to `rand(` and `srand(`, such as `$otp = rand(100000, 999999);` in PHP, `code = rand(1000..9999)` in Ruby, and `srand(time(NULL));` in C. These are general-purpose pseudo-random generators. PHP's manual says `rand()` must not be used for cryptographic purposes or for values that have to be unguessable, and both PHP and Ruby document that seeding with a known value makes the sequence repeatable. A seed taken from the clock is a known value to anyone who can guess the time.

The rule's kind is `review`, and most hits are harmless. The question for each hit is whether the value is a secret, or whether someone gains by predicting it.

## When a hit is a finding

- The value becomes an OTP, a verification or reset code, a session or CSRF token, an API key, a temporary password, or an invite, voucher or gift-card code with money value.
- It names a file or URL that is the only protection on a resource.
- It decides a draw or a shuffle with money or fairness at stake.

A short code is a second weakness on top of the generator. Six digits from a perfect generator still fall to guessing when nothing limits attempts, so check for an attempt limit and an expiry too.

## When it is harmless

- Jitter, sampling, A/B bucketing, picking a server, test data.
- `srand(42)` in a test or a simulation that needs a repeatable sequence.

## What to do instead

In PHP, `random_int()` and `random_bytes()` use the operating system's secure generator:

```php
$otp = random_int(100000, 999999);
$token = bin2hex(random_bytes(32));
```

In Ruby, use `SecureRandom`:

```ruby
require 'securerandom'

otp = SecureRandom.random_number(1_000_000).to_s.rjust(6, '0')
token = SecureRandom.urlsafe_base64(32)
```

In C, Perl and SQL, find the platform's secure generator in its own documentation. Drop `srand()` calls that only existed to seed `rand()`.

## What the rule cannot see

- It is case-sensitive, so SQL written as `RAND()` is missed and only `rand()` is matched.
- `mt_rand()` and `uniqid()` in PHP are listed under `PHP_CRYPTO`, and Ruby's `Random.rand` under `RUBY_CRYPTO`.
- In Ruby, `Array#sample`, `Array#shuffle` and `Random.new.rand` use the same generator and fire no rule. Search for them by hand near code that makes tokens.
- It matches any function called `rand`, including one a project defines for itself in JavaScript or Python. Check what the call resolves to.
- C and C++ have no rules of their own. This rule still matches a bare `rand(` or `srand(` there, but not C++'s `std::rand()` or `::rand()`. The scan summary carries a `no rules for:` note that names C/C++ when the repository has `.c`, `.cc`, `.cpp`, `.cxx` or `.hpp` files; it does not count `.h` files. Read such a file by hand.

## References

- [PHP manual: rand()](https://www.php.net/manual/en/function.rand.php)
- [PHP manual: random_int()](https://www.php.net/manual/en/function.random-int.php)
- [Ruby documentation: Random](https://docs.ruby-lang.org/en/master/Random.html)
- [Ruby documentation: SecureRandom](https://docs.ruby-lang.org/en/master/SecureRandom.html)
