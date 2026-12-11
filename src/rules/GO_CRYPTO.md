---
title: math/rand and crypto/md5 in Go: when are they unsafe?
description: math/rand, crypto/md5, crypto/sha1 and tls.VersionTLS10 in Go: when an import is a real finding, when it is harmless, and the crypto/rand fix.
languages: Go
related: TLS_OFF, TLS_OLD, CSPRNG_GOOD, HMAC_WEAK, SIG_COMPARE, SSH_HOSTKEY_OFF
cwe: CWE-327, CWE-328, CWE-338
---

`GO_CRYPTO` is the catch-all rule for Go. It flags imports of `"crypto/md5"`, `"crypto/sha1"`, `"crypto/des"`, `"crypto/rc4"`, `"crypto/dsa"` and `"math/rand"`, legacy packages under `golang.org/x/crypto` (`md4`, `ripemd160`, `blowfish`, `tea`, `xtea`, `cast5`, `twofish`), the calls `md5.New`, `md5.Sum`, `sha1.New`, `sha1.Sum`, `des.New...` and `rc4.New...`, and `tls.VersionSSL30`, `tls.VersionTLS10` and `tls.VersionTLS11`. The rule's kind is `review`. An import is a lead, not a verdict: follow it to the code that uses the package and ask what that code protects.

## When a hit is a finding

- **`math/rand` makes a secret**: an OTP, a reset or session token, an API key, a voucher code. The Go documentation says the package should not be used for security-sensitive work.
- **MD5 or SHA-1 hashes passwords**, or signs or checks content that an attacker chooses.
- **DES, 3DES, RC4 or a legacy `x/crypto` cipher** protects data.
- **`MinVersion: tls.VersionTLS10`** or `VersionTLS11` on a server or client: TLS 1.0 and 1.1 are still enabled.

## When it is harmless

- `math/rand` for jitter, backoff, sampling, load balancing or test data.
- MD5 or SHA-1 for cache keys, ETags or content addressing where a collision gains nothing.
- `hmac.New(sha1.New, key)` that a provider dictates. HMAC-SHA1 does not rely on collision resistance, so rate it Low unless the key is weak.
- Tests and fixtures.

## What to do instead

Use `crypto/rand` for anything secret, `crypto/sha256` for digests, and TLS 1.2 as the minimum:

```go
token := rand.Text()
n, err := rand.Int(rand.Reader, big.NewInt(1000000))
if err != nil {
	panic(err)
}
otp := fmt.Sprintf("%06d", n)
sum := sha256.Sum256(data)
cfg := &tls.Config{MinVersion: tls.VersionTLS12}
```

Here `rand` is `crypto/rand`, whose `Text` (Go 1.24 and later) returns a string with at least 128 bits of randomness. A changed hash or cipher in stored data needs a migration: accept both for a period, write only the new one, then remove the old.

## What the rule cannot see

- **`"math/rand/v2"`** is not matched, and neither are the `rand.Intn` or `rand.IntN` calls themselves. Search for the v2 import by hand.
- **`InsecureSkipVerify: true`** is listed under `TLS_OFF`, and `ssh.InsecureIgnoreHostKey()` under `SSH_HOSTKEY_OFF`.
- **Defaults.** A `tls.Config` with no `MinVersion` uses the default of the Go toolchain that builds the program, and the package documentation gives TLS 1.2 as the current minimum. The `go` line in `go.mod`, a `//go:debug` line or the `GODEBUG` variable can change some defaults, so read all three. See `TLS_OLD`.

## References

- [math/rand, Go package documentation](https://pkg.go.dev/math/rand)
- [math/rand/v2, Go package documentation](https://pkg.go.dev/math/rand/v2)
- [crypto/rand, Go package documentation](https://pkg.go.dev/crypto/rand)
- [crypto/md5, Go package documentation](https://pkg.go.dev/crypto/md5)
- [crypto/tls, Go package documentation](https://pkg.go.dev/crypto/tls)
- [Go, Backwards Compatibility, and GODEBUG](https://go.dev/doc/godebug)
