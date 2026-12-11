---
title: StrictHostKeyChecking=no: risk of SSH host-key checks off
description: StrictHostKeyChecking=no, UserKnownHostsFile=/dev/null, InsecureIgnoreHostKey or AutoAddPolicy: when it is a finding, when harmless, and how to pin the key.
languages: Shell, Config files, YAML, Python, Go
related: SSH_ALGO, TLS_OFF, PRIVKEY, SECRET_DEFAULT, HARD_KEY
cwe: CWE-322
---

`SSH_HOSTKEY_OFF` flags SSH clients set up to trust a server key they have never seen: `StrictHostKeyChecking=no` (or `off`, `false`), Go's `ssh.InsecureIgnoreHostKey()`, paramiko's `AutoAddPolicy`, and `UserKnownHostsFile=/dev/null`, which forgets every key so that each connection meets the server for the first time. The host key is how an SSH client knows it reached the right server. Without the check, whoever sits on the network path can pose as the server and receive the files, the commands and, when `sshpass` supplies one, the password. The rule's kind is `review`, because what that costs depends on what is sent and over which network. It is very common in deploy scripts and CI jobs.

## When a hit is a finding

- A deploy or CI job that sends code, secrets or a password to a server across a network you do not control. Rate it by what an impostor would receive.
- A production service that opens SFTP or SSH connections to a partner with the check off, so the files it sends or fetches could come from anyone on the path.

## When it is harmless

- A throwaway target the script created a moment ago, such as a test container on the same machine, where no secret is sent.
- Local development scripts and tests that only reach localhost.

## What to do instead

Pin the host key. Capture the server's `known_hosts` line once, over a channel you trust, store it with the CI secrets, and point SSH at it with checking on:

```bash
known_hosts="$(mktemp)"
printf '%s\n' "$DEPLOY_KNOWN_HOSTS" > "$known_hosts"
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" \
  deploy@host.example 'bash deploy.sh'
```

In Go, replace `ssh.InsecureIgnoreHostKey()` with `ssh.FixedHostKey(key)`, where `key` comes from the stored line through `ssh.ParseKnownHosts`. In paramiko, load the stored file with `load_host_keys` and leave the policy at `RejectPolicy`, the default.

## What the rule cannot see

- **`accept-new`.** `StrictHostKeyChecking=accept-new` is not flagged. It refuses a changed key but adds an unknown one without asking, and on a CI runner that starts with an empty `known_hosts`, every run meets the server for the first time.
- **paramiko's `WarningPolicy`.** It accepts an unknown key after logging a warning, and it is not matched.
- **Other spellings and tools.** The keyword in lower case, as in `-o stricthostkeychecking=no`, is not matched, and neither are Ansible's `host_key_checking = False` or `ANSIBLE_HOST_KEY_CHECKING=False`, JSch's `setConfig("StrictHostKeyChecking", "no")`, or the host-key options of other SSH libraries.
- **`ssh-keyscan` before every connection.** A CI job that fetches the key this way on each run trusts whatever key answers, which is no better than switching the check off.

## References

- [ssh_config manual page](https://man.openbsd.org/ssh_config)
- [Go x/crypto/ssh package](https://pkg.go.dev/golang.org/x/crypto/ssh)
- [Paramiko client documentation](https://docs.paramiko.org/en/stable/api/client.html)
