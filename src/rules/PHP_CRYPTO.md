---
title: mt_rand, uniqid, crypt() and mcrypt: weak crypto in PHP
description: mt_rand, uniqid, crypt() and mcrypt in PHP: when a hit is a real token, password or encryption problem, when it is harmless, and the random_bytes fix.
languages: PHP
related: MD5_CALL, RAND_CALL, DATE_TOKEN, SIG_COMPARE, KDF, CIPHER_ALGO, CSPRNG_GOOD
cwe: CWE-327, CWE-338, CWE-916
---

`PHP_CRYPTO` is the catch-all rule for PHP. It flags `mcrypt_*`, `crypt()`, `openssl_encrypt` and `openssl_decrypt`, `password_hash`, the generators `mt_rand`, `mt_srand`, `lcg_value`, `uniqid`, `str_shuffle` and `array_rand`, `crc32`, and the `hash*()` functions with `md2`, `md4`, `md5`, `sha1`, `crc32` or `adler32`. The rule's kind is `review`: it mixes weak calls with sound ones, so ask of each hit what the value protects.

## When a hit is a finding

- **`mcrypt_*` in code that still runs.** The extension was deprecated in PHP 7.1 and moved out of core in PHP 7.2, so this is a finding wherever it is reached.
- **`crypt()` used to hash new passwords.** The PHP manual says none of its algorithms suits new passwords: the standard DES, extended DES and MD5 (`$1$`) variants are far too fast to resist offline cracking, and the run time of SHA-256 and SHA-512 crypt grows with the square of the input length. A `crypt()` call that only checks old hashes during a migration is fine.
- **`mt_rand`, `uniqid`, `str_shuffle`, `lcg_value` or `array_rand` making a secret**: an OTP, a reset or session token, an API key, a voucher code. The manual says `mt_rand` and `uniqid` must not be used where values have to be unguessable. Hashing the result, as in `md5(uniqid())`, does not help.
- **`hash('md5' | 'sha1', ...)` on passwords**, or over content an attacker chooses where the hash serves as a signature. `crc32` is a checksum, so it proves nothing against someone who can change the data.
- **`openssl_encrypt`** with ECB, CBC without a MAC, or a literal key. There is no key derivation: a short key is padded with zero bytes without a warning.
- **`password_hash`** with a bcrypt cost below 10.

## When it is harmless

- `password_hash` with `PASSWORD_DEFAULT` or a reasonable cost.
- `mt_rand` and `array_rand` for shuffling, sampling or test data, and `uniqid` for a name that only has to be unique.
- `crc32` and MD5 for cache keys and sharding.
- HMAC-SHA1 that a provider dictates: report it as forced by a third party.

## What to do instead

Use `password_hash` and `password_verify`, and `random_bytes` or `random_int` for anything secret. Moving stored hashes is a migration: verify with the old scheme at login, write the new hash, and remove the old code once no account needs it.

```php
$hash = password_hash($password, PASSWORD_DEFAULT);
$ok = password_verify($password, $hash);
$token = bin2hex(random_bytes(32));
$otp = str_pad((string) random_int(0, 999999), 6, '0', STR_PAD_LEFT);
```

For encryption, use `openssl_encrypt` with `aes-256-gcm`, a 32-byte key from configuration, a fresh IV from `random_bytes`, and the 16-byte tag stored with the ciphertext. Before `openssl_decrypt`, reject any tag that is not 16 bytes: the manual says the function does not check its length.

## What the rule cannot see

`md5()` and `sha1()` called directly appear under `MD5_CALL`, `rand()` under `RAND_CALL`. A method named `crypt`, as in `$this->crypt(`, is skipped. Loose `==` on hashes in PHP is a finding of its own. `SIG_COMPARE` reports some shapes, such as `md5($p) == $row['password']`, but `$hash == $stored` fires no rule.

## References

- [crypt, PHP manual](https://www.php.net/manual/en/function.crypt.php)
- [openssl_encrypt, PHP manual](https://www.php.net/manual/en/function.openssl-encrypt.php)
- [mt_rand, PHP manual](https://www.php.net/manual/en/function.mt-rand.php)
- [uniqid, PHP manual](https://www.php.net/manual/en/function.uniqid.php)
- [openssl_decrypt, PHP manual](https://www.php.net/manual/en/function.openssl-decrypt.php)
- [Deprecated features in PHP 7.1.x, PHP manual](https://www.php.net/manual/en/migration71.deprecated.php)
- [Other changes in PHP 7.2.x, PHP manual](https://www.php.net/manual/en/migration72.other-changes.php)
