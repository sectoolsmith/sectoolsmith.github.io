---
title: minVersion and ssl_protocols: is TLS 1.0 or 1.1 still on?
description: minVersion, ssl_protocols and ELBSecurityPolicy settings: when one still allows SSLv3, TLS 1.0, TLS 1.1 or weak ciphers, when it is fine, and the fix.
languages: JavaScript, TypeScript, Python, YAML, Config files
related: TLS_OFF, GO_CRYPTO, JAVA_DOTNET_CRYPTO, SSH_ALGO, CIPHER_ALGO
cwe: CWE-327, CWE-757
---

`TLS_OLD` lists the places where TLS protocol versions and cipher suites are set: `minVersion`, `secureProtocol` and `ciphers` in Node.js, `PROTOCOL_TLSv1` and `PROTOCOL_TLSv1_1` in Python, `ssl_protocols` and `ssl_ciphers` in nginx, `SSLProtocol` and `SSLCipherSuite` in Apache, `ssl-default-bind` in HAProxy, and load-balancer or CDN security policies such as `ELBSecurityPolicy` and `minimum_protocol_version`. The rule's kind is `review`: most hits are fine, such as `minVersion: 'TLSv1.2'`. Ask of each hit which versions and suites it lets through.

## When a hit is a finding

- SSLv3, TLS 1.0 or TLS 1.1 is enabled. RFC 8996 deprecates TLS 1.0 and 1.1. Usually a Medium.
- A cipher list that allows RC4, 3DES, export or NULL suites.
- An old load-balancer or CDN security policy that still offers those versions or suites. Check the policy name against the provider's own list.

## When it is harmless

- The setting raises the floor: `minVersion: 'TLSv1.2'`, `ssl_protocols TLSv1.2 TLSv1.3;`.
- An old version named only to switch it off, such as `SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1` or an `SSL_OP_NO_` flag.
- A setting in a file that is not deployed. A setting in a file is evidence of intent, not of what runs, so confirm with the deployed configuration when the rating depends on it.

## What to do instead

Set TLS 1.2 as the minimum with AEAD suites, and allow TLS 1.3 where the stack supports it. In Node.js, replace `secureProtocol` with `minVersion`, which the Node.js documentation recommends:

```js
const tls = require('node:tls');

const context = tls.createSecureContext({ minVersion: 'TLSv1.2' });
```

In Python, create the context with `ssl.PROTOCOL_TLS_CLIENT` or `ssl.PROTOCOL_TLS_SERVER` and set `minimum_version = ssl.TLSVersion.TLSv1_2`. If an old client still needs TLS 1.0, report it with the client named, and plan its retirement.

## What the rule cannot see

- **Defaults.** What the code leaves unsaid, the runtime decides, and the defaults depend on the language, library and server version. Note the runtime version and check its release notes rather than assuming.
- **Go and .NET.** Go's `MinVersion: tls.VersionTLS10` fires `GO_CRYPTO`, and .NET's `SecurityProtocolType.Tls` fires `JAVA_DOTNET_CRYPTO`.
- **Masked policy names.** The output may mask a value such as `ssl_policy = "ELBSecurityPolicy-..."` as if it were a secret. Open the file to read it.

## References

- [RFC 8996: Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996.html)
- [Node.js TLS documentation](https://nodejs.org/api/tls.html)
- [Python ssl module](https://docs.python.org/3/library/ssl.html)
