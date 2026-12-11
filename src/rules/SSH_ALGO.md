---
title: diffie-hellman-group1-sha1, ssh-dss: legacy SSH algorithms
description: diffie-hellman-group1-sha1, ssh-dss, 3des-cbc or hmac-md5 in SSH settings: when a legacy algorithm is a finding, when it is scoped well, and the fix.
languages: Config files, Shell, JavaScript, TypeScript, Go
related: SSH_HOSTKEY_OFF, TLS_OLD, SIG_ALG_WEAK, CIPHER_ALGO, KEY_SIZE
cwe: CWE-327
---

`SSH_ALGO` flags SSH algorithm names that are legacy, and the settings that choose them: key exchange such as `diffie-hellman-group1-sha1` and `diffie-hellman-group14-sha1`, host keys such as `ssh-dss` and a quoted `'ssh-rsa'`, ciphers such as `3des-cbc`, `arcfour`, `blowfish-cbc` and the `aes*-cbc` modes, MACs such as `hmac-md5` and `hmac-sha1`, and the `kex:` and `serverHostKey` options of SSH client libraries. OpenSSH leaves `diffie-hellman-group1-sha1` out of its defaults because it is weak, OpenSSH 10.0 removed `ssh-dss` altogether, and RFC 9142 says `diffie-hellman-group1-sha1` should not be implemented and lowers `diffie-hellman-group14-sha1` to optional. The rule's kind is `review`. Nearly every hit is there to reach one old server, so ask which server needs it and how far the setting reaches.

## When a hit is a finding

- The legacy list is set as a global default, in a `Host *` block, at the top of a shared config, or on the client object every connection uses. Every connection then offers it, not only the one that needs it.
- Nobody can name the server it is for, or that server has since been upgraded. The setting is then left over and can go.

## When it is harmless

- It is scoped to the one host that needs it, and the peer is named. Report it as forced by a third party, rated Low when there is a plan to retire it, and ask whether the peer can move to current algorithms.
- An algorithm name in a deny-list, such as a `-` prefix in `KexAlgorithms` that removes it, or in a comment or a test.

## What to do instead

Keep the legacy algorithm for the host that needs it, and add it to the defaults with `+` instead of replacing them. OpenSSH then still prefers its current algorithms when the server offers them:

```text
Host sftp.partner.example
    KexAlgorithms +diffie-hellman-group14-sha1
    HostKeyAlgorithms +ssh-rsa
```

An `ssh-dss` host key cannot be kept this way on OpenSSH 10.0 or later: the client rejects `+ssh-dss` as a bad option, so the peer needs a new host key. In an SSH library, set the algorithm list on the connection to that server only, not on a shared default. Then put a date on it with the owner of the peer.

## What the rule cannot see

- **Unquoted `ssh-rsa`.** In `ssh_config` it is written without quotes and does not match, so a `HostKeyAlgorithms +ssh-rsa` line goes unseen. In the example above, only the `KexAlgorithms` line matches.
- **Overlap with other rules.** A quoted `'aes128-cbc'` also fires `CIPHER_ALGO`, and `hmac-md5` and `hmac-sha1` also fire `SIG_ALG_WEAK`. Judge the line once.
- **Any `kex:` key.** The rule fires on any option named `kex`, whatever it holds.

## References

- [OpenSSH: legacy options](https://www.openssh.org/legacy.html)
- [OpenSSH 10.0 release notes](https://www.openssh.org/txt/release-10.0)
- [ssh_config manual page](https://man.openbsd.org/ssh_config)
- [RFC 9142: Key Exchange Method Updates for SSH](https://www.rfc-editor.org/rfc/rfc9142.html)
