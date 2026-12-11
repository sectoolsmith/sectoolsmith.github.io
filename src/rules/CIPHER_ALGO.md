---
title: Is 'aes-256-cbc' secure? DES, RC4 and cipher names in code
description: Is 'aes-256-cbc', 'des-ede3-cbc' or 'rc4' in your code a problem? Which cipher names are findings, which are harmless, and what to use instead.
languages: JavaScript, TypeScript, Python, PHP, Java, Ruby, SQL, YAML, Config files
related: ECB, CIPHER_IV, STATIC_IV, CIPHER_NOIV, JAVA_DOTNET_CRYPTO, PHP_CRYPTO, RUBY_CRYPTO
cwe: CWE-327
---

`CIPHER_ALGO` finds a cipher name written as a quoted string: `'des-ede3-cbc'`, `"DESede"`, `'rc4'`, `'blowfish'`, `'aes-256-cbc'`, `'aes-256-gcm'`, `'chacha20-poly1305'` and similar. Good choices are listed as well as weak ones, which is why the rule's kind is `review`. The question for each hit is which algorithm and mode it names, and what the encryption protects. In short: `'aes-256-cbc'` is sound only with a MAC over the IV and ciphertext, AES-GCM and ChaCha20-Poly1305 are the usual choice, and DES, 3DES and RC4 are legacy ciphers to replace.

## When a hit is a finding

- **DES, 3DES, RC4, RC2, Blowfish or IDEA**: legacy ciphers.
- **Any `-ecb` mode.** Identical plaintext blocks encrypt to identical ciphertext blocks, so structure leaks. `ECB` fires on the same line.
- **AES-CBC, CTR, CFB or OFB with no MAC over the IV and ciphertext.** The data is malleable, and CBC with distinguishable padding errors is a padding oracle. Usually Medium, and High when the ciphertext comes back from an untrusted party, such as a cookie, a URL parameter or a token.
- **AES-GCM, AES-CCM or ChaCha20-Poly1305** are good choices. They are only a finding when the nonce repeats under one key or the authentication tag is never checked on decrypt.

## When it is harmless

- The name sits in a deny-list, a comment, or migration code that exists to move away from it.
- A third party dictates the cipher. Report it as forced by a third party and name the provider.
- Tests and fixtures, and plain words that happen to match, such as a `'des'` string in a French or Spanish label.

## When there are many hits

Pull out legacy ciphers and ECB first:

```bash
awk -F'\t' '$2 == "CIPHER_ALGO"' hits.tsv | grep -iE "[\"'](des|3des|des3|desede|tripledes|rc[24]|blowfish|bf|idea|seed)\b|ecb"
```

Then read each CBC or CTR hit for a MAC, and each GCM hit for the nonce and the tag check.

## What to do instead

Use AES-256-GCM or ChaCha20-Poly1305 with a fresh random nonce for every message and the tag verified. In Node.js that is `crypto.createCipheriv('aes-256-gcm', key, crypto.randomBytes(12))`, with `getAuthTag()` on encrypt and `setAuthTag()` on decrypt. In PHP, `openssl_encrypt` with `'aes-256-gcm'` returns the tag through its `$tag` argument. On decrypt, check that the tag is 16 bytes long before you pass it to `openssl_decrypt`, which does not check its length. In Python, the `cryptography` package's `AESGCM` takes a nonce from `os.urandom(12)`. A vetted high-level API such as libsodium secretbox, Fernet or Tink also works.

Stored ciphertext changes format, so plan a migration: read both for a period, write only the new one, then remove the old one.

## What the rule cannot see

The name has to be in quotes and spelled the OpenSSL way, and not every OpenSSL name is on the list: `'idea'` on its own, `'cast5-cbc'` and plain `'chacha20'`, which has no MAC, are not listed. Search for those by hand. Java's `"AES/CBC/PKCS5Padding"`, an unquoted YAML value such as `cipher: aes-256-cbc` and `openssl enc -aes-256-cbc` on a command line are not listed here.

## References

- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- [PHP openssl_encrypt](https://www.php.net/manual/en/function.openssl-encrypt.php)
- [PHP openssl_decrypt](https://www.php.net/manual/en/function.openssl-decrypt.php)
- [cryptography: authenticated encryption](https://cryptography.io/en/latest/hazmat/primitives/aead/)
