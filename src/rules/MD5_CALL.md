---
title: md5() and sha1() calls in PHP, SQL and JavaScript
description: md5($password), sha1() and SQL MD5() calls in PHP, JavaScript and SQL: when the hash is a finding, when it is harmless, and the password_hash fix.
languages: PHP, JavaScript, TypeScript, SQL
related: MD5_LIB, HASH_MD5, PHP_CRYPTO, KDF, DATE_TOKEN, SIG_COMPARE, HASH_NAME
cwe: CWE-328, CWE-916
---

`MD5_CALL` finds bare calls to `md5(`, `MD5(`, `sha1(` and `SHA1(`: PHP's built-in `md5()` and `sha1()`, JavaScript helpers from packages such as `md5`, and the SQL functions of the same name. It also finds node-forge's `forge.md.md5.create()` and `forge.md.sha1.create()`. The rule's kind is `weak`. MD5 collisions are practical and SHA-1 collisions have been demonstrated, but what matters is what the hash protects. Ask of each hit: what does the code trust this value for?

## When a hit is a finding

- **Passwords, PINs or security answers.** `md5($password)` and `SELECT ... WHERE password = MD5(?)` store passwords with a hash that can be tried billions of times a second. A salt does not change that.
- **Signatures and integrity checks over input an attacker picks**: a document, a download, a licence file.
- **Tokens from guessable input**, such as `md5($email . time())` for a reset link. Report it as a predictable token, because a stronger hash would not fix it. `DATE_TOKEN` often fires on the same line.
- **Home-made MACs** such as `md5($secret . $message)`, which can be extended without the secret.

## When it is harmless

- Cache keys, ETags, file de-duplication and Gravatar URLs, where nobody gains from a collision.
- A payment gateway or other provider that dictates an MD5 signature. Report it as forced by a third party and name the provider, then check the team's own comparison and key.
- Tests, fixtures and seed scripts that do not ship.

## What to do instead

In PHP, `password_hash` and `password_verify` for passwords, and `hash_hmac` with `hash_equals` when a key is involved:

```php
$hash = password_hash($password, PASSWORD_DEFAULT);
if (password_verify($input, $hash)) {
    // signed in
}

$key = getenv('WEBHOOK_KEY');
if ($key === false || strlen($key) < 32) {
    throw new RuntimeException('WEBHOOK_KEY is missing or too short');
}
$mac = hash_hmac('sha256', $payload, $key);
$valid = is_string($receivedMac) && hash_equals($mac, $receivedMac);
```

The key check matters: `getenv` returns `false` for a missing variable, and an empty key would accept MACs anyone can compute. `password_hash` is listed under `PHP_CRYPTO`, which is expected.

`password_hash` output can grow, so the PHP manual suggests a column of 255 bytes. Existing MD5 passwords need a migration: check the old hash at login, store the new one, and drop the old scheme when nobody is left on it. [Migrating password hashes](/weak-crypto-scan/migrate-password-hashes/) shows how to do it without a mass reset. In MySQL, `SHA2(value, 256)` replaces `MD5()` and `SHA1()` for integrity, but not for passwords. In JavaScript, use `crypto.createHash('sha256')`.

## What the rule cannot see

- **Method calls in JavaScript.** `utils.md5(value)` and `helper.md5(value)` are left out on purpose, and so are names such as `getMd5(` or `md5Hex(`. PHP method calls such as `$this->md5(` and `Hash::md5(` still fire the rule, so open the helper and see what it hashes.
- **Other PHP forms.** `md5_file()` is not matched, and `hash('md5', ...)` is reported under `PHP_CRYPTO`.
- **Python by accident.** After `from hashlib import md5`, the call `md5(data)` fires this rule, not `PY_HASH`. Judge it the same way.

## References

- [PHP manual: md5](https://www.php.net/manual/en/function.md5.php)
- [PHP manual: password_hash](https://www.php.net/manual/en/function.password-hash.php)
- [MySQL: Encryption and Compression Functions](https://dev.mysql.com/doc/refman/en/encryption-functions.html)
