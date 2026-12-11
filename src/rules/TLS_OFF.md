---
title: rejectUnauthorized: false, verify=False: TLS checks off
description: What rejectUnauthorized: false, verify=False, InsecureSkipVerify and curl -k risk, when a switched-off TLS certificate check is a finding, and how to fix it.
languages: JavaScript, TypeScript, Python, Go, PHP, Java, C#, Shell, YAML, XML, Config files
related: TLS_OLD, SSH_HOSTKEY_OFF, JAVA_DOTNET_CRYPTO, GO_CRYPTO, RUBY_CRYPTO, APPLE_CRYPTO
cwe: CWE-295, CWE-319
---

`TLS_OFF` flags settings that switch off certificate or hostname verification, or TLS itself: `rejectUnauthorized: false` and `NODE_TLS_REJECT_UNAUTHORIZED` in Node.js, `verify=False`, `CERT_NONE` and `_create_unverified_context` in Python, `InsecureSkipVerify` in Go, `curl -k`, `wget --no-check-certificate`, `sslmode=disable` and `useSSL=false` in database URLs, and `usesCleartextTraffic="true"` in an Android manifest. Without verification, anyone on the network path can present their own certificate and read or change the traffic. The rule's kind is `weak`. Ask of each hit where the connection goes and what travels on it.

## When a hit is a finding

- Production code that talks across an untrusted network: third-party APIs, cloud databases, object stores, mail servers. With credentials or personal data on the connection, that is a High.
- A process-wide switch, such as `NODE_TLS_REJECT_UNAUTHORIZED=0` or an unverified context set as Python's default, is worse than a per-request one, because it covers every connection the process makes.
- `sslmode=disable` or `useSSL=false` on a database link between hosts: there is no encryption at all.
- `usesCleartextTraffic="true"` in the main Android manifest, unless a network security config narrows it to named hosts.
- Internal service-to-service calls, switched off because nobody configured the private CA. Still a finding, since the right fix is to trust that CA, but rated lower by network position.

## When it is harmless

- Local development scripts, test suites against localhost, one-off tooling. Check that a "dev only" flag cannot be switched on in production by a missing environment variable.
- A database URL for a local socket, or a debug-only Android manifest.
- Some settings are listed whatever their value, such as `checkServerIdentity:`, `CURLOPT_SSL_VERIFYPEER`, `NODE_TLS_REJECT_UNAUTHORIZED` and `PYTHONHTTPSVERIFY`. Read the value: the Node.js documentation says only `0` switches validation off, so `NODE_TLS_REJECT_UNAUTHORIZED=1` is harmless.

## What to do instead

Trust the right CA and keep hostname checking on. For an internal service, load its CA bundle:

```js
const fs = require('node:fs');
const https = require('node:https');

const agent = new https.Agent({ ca: fs.readFileSync(process.env.INTERNAL_CA_FILE) });
https.get('https://billing.internal.example/health', { agent }, (res) => res.resume())
  .on('error', (err) => console.error(err.message));
```

The `ca` option replaces the default list of trusted CAs, so give this agent only to the calls that go to that service. With Python's `requests`, pass the bundle path instead of `False`:

```python
resp = requests.get(url, verify=os.environ["INTERNAL_CA_FILE"])
```

In Go, remove `InsecureSkipVerify` and put the CA in `tls.Config.RootCAs`.

## What the rule cannot see

- **A computed value.** `rejectUnauthorized: process.env.NODE_ENV === 'production'` is not matched. Python's `check_hostname = False` is not matched either.
- **Other spellings.** `curl -k` is matched only when `-k` is in the first group of flags, as in `curl -sk`, so `curl -s -k URL` and `curl URL -k` fire no rule (`--insecure` is matched anywhere). PHP's `'verify_peer' => false`, aiohttp's `ssl=False`, Faraday's `ssl: { verify: false }` and `insecure_skip_verify: true` in YAML are not matched either. Search for them by hand.
- **Encryption without verification.** `sslmode=require` and `sslmode=prefer` are not matched. The PostgreSQL documentation lists them as giving no protection against a man in the middle and recommends `verify-full`.
- **Other languages.** Ruby's `VERIFY_NONE`, trust-all Java managers and .NET's `ServerCertificateValidationCallback` are listed under `RUBY_CRYPTO` and `JAVA_DOTNET_CRYPTO`.

## References

- [Node.js TLS documentation](https://nodejs.org/api/tls.html)
- [Requests: SSL certificate verification](https://requests.readthedocs.io/en/latest/user/advanced/)
- [Go crypto/tls: Config](https://pkg.go.dev/crypto/tls)
- [NODE_TLS_REJECT_UNAUTHORIZED, Node.js command-line documentation](https://nodejs.org/api/cli.html#node_tls_reject_unauthorizedvalue)
- [SSL support, libpq, PostgreSQL documentation](https://www.postgresql.org/docs/current/libpq-ssl.html)
