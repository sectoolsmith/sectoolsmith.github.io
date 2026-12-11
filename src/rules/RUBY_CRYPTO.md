---
title: Digest::MD5, VERIFY_NONE, Random.rand: weak crypto in Ruby
description: Digest::MD5, OpenSSL::SSL::VERIFY_NONE, DES ciphers and Random.rand in Ruby and Perl: when each is a finding, when it is harmless, and what to use.
languages: Ruby, Perl
related: TLS_OFF, ECB, CIPHER_ALGO, HMAC_WEAK, RAND_CALL, CSPRNG_GOOD, KDF
cwe: CWE-327, CWE-328, CWE-338, CWE-295
---

`RUBY_CRYPTO` is the catch-all rule for Ruby. It flags `Digest::MD5` and `Digest::SHA1`, `OpenSSL::Digest` with MD5 or SHA-1, `OpenSSL::Cipher.new` with a DES, RC4, Blowfish (`bf-`) or ECB name, `OpenSSL::Cipher::DES`, `RC4` and `BF`, `OpenSSL::HMAC` with `md5` or `sha1`, `OpenSSL::SSL::VERIFY_NONE`, and `Random.rand` and `Random.new_seed`. Because `Digest::MD5` is also a Perl module, `use Digest::MD5` in Perl is listed too. The rule's kind is `review`: ask of each hit what the value protects.

## When a hit is a finding

- **`Digest::MD5` or `Digest::SHA1` on passwords**, or as a signature over content an attacker chooses. A token made by hashing guessable input, such as an email address and the time, is a predictable token whatever the hash.
- **A DES, 3DES, RC4 or Blowfish cipher, or any ECB mode**, protecting data. ECB also fires `ECB`.
- **`VERIFY_NONE`** on a connection that carries credentials or personal data across an untrusted network. The client then accepts any certificate, so it is `TLS_OFF` in other words.
- **`Random.rand` making a secret**: an OTP, a reset token, an API key, a voucher code. The Ruby documentation says to use `SecureRandom` for security purposes.

## When it is harmless

- MD5 or SHA-1 for cache keys, ETags or de-duplication where a collision gains nothing.
- HMAC-SHA1 that a provider dictates. Report it as forced by a third party.
- `VERIFY_NONE` in a local development script or a test against localhost. Check that nothing can switch it on in production.
- `Random.rand` for jitter, sampling or test data.

## What to do instead

Use `SecureRandom` for secrets, and SHA-256 for digests and HMACs:

```ruby
require 'openssl'
require 'securerandom'

token = SecureRandom.hex(32)
otp = format('%06d', SecureRandom.random_number(1_000_000))
digest = OpenSSL::Digest.new('SHA256').hexdigest(data)
mac = OpenSSL::HMAC.hexdigest('SHA256', key, data)
```

On connections, set `verify_mode` to `OpenSSL::SSL::VERIFY_PEER`. For a private CA, point the client at that CA instead of turning verification off. For encryption use `OpenSSL::Cipher.new('aes-256-gcm')` with a fresh IV per message. On decrypt, reject any tag that is not 16 bytes before you set `auth_tag`: the Ruby documentation says GCM accepts shorter tags. Records encrypted or hashed the old way need a migration: read both for a period, write only the new one, then remove the old.

## What the rule cannot see

- `OpenSSL::Cipher::AES.new(128, :ECB)` fires no rule at all, because the mode is a symbol and not a cipher name.
- `Random.new.rand` and `Kernel#rand` are not matched here. A bare `rand(` call is listed under `RAND_CALL`.
- Password hashing through `BCrypt::Password` shows up under `KDF`.

## References

- [Random, Ruby documentation](https://docs.ruby-lang.org/en/master/Random.html)
- [Random::Formatter, Ruby documentation](https://docs.ruby-lang.org/en/master/Random/Formatter.html)
- [OpenSSL::Cipher, Ruby documentation](https://docs.ruby-lang.org/en/master/OpenSSL/Cipher.html)
