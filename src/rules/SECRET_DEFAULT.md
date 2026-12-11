---
title: process.env.JWT_SECRET || 'secret': hardcoded fallbacks
description: Why process.env.JWT_SECRET || 'secret' and other environment variables with a hardcoded fallback are findings, when they are not, and how to fail at startup.
languages: JavaScript, TypeScript, Python, PHP, Ruby, Java, C#, Shell, YAML, Config files
related: HARD_KEY, KEY_LITERAL, JWT_SIGN, JWT_VERIFY, KEY_ASSIGN
cwe: CWE-1188, CWE-798
---

`SECRET_DEFAULT` fires when a secret is read from the environment or from configuration with a literal value to fall back on: `process.env.JWT_SECRET || 'secret'` or `?? '...'`, Python's `os.environ.get('SECRET_KEY', '...')` and `os.getenv(...) or '...'`, Laravel's `env('APP_KEY', '...')`, Ruby's `ENV.fetch('JWT_SECRET', '...')`, .NET's `GetEnvironmentVariable(...) ?? "..."`, `${JWT_SECRET:-...}` in shell and compose files, and Spring's `${jwt.secret:...}`. The name has to contain a word such as `SECRET`, `KEY`, `TOKEN`, `PASSWORD` or `SALT`.

The rule's kind is `weak`. If the variable is ever unset, the service runs on a value that anyone with the source can read. Ask of each hit: does any environment run on the fallback, and was the literal ever a real value?

## When a hit is a finding

- **Any fallback for a real secret**, even when production sets the variable, because nothing fails when it does not. Medium when production does not use the fallback.
- **The literal is the real production value**, pasted from a working environment. That raises the severity.

When the code cannot tell you whether any environment runs on the fallback, report it as conditional, for example Critical if any environment runs on the fallback and Medium otherwise. Count it at the higher rating in the summary and put the question to the owner.

## When it is harmless

- The name matches but the value is not a secret, as in `process.env.PUBLIC_KEY_URL || 'https://keys.example/jwks.json'`.
- Tests, fixtures and examples. Confirm with the imports or the build config that the file does not ship.

## What to do instead

Read the variable without a default and fail at startup when it is missing:

```js
const jwtSecret = process.env.JWT_SECRET;
if (!jwtSecret) {
  throw new Error('JWT_SECRET is not set');
}
```

In Python, `os.environ['SECRET_KEY']` raises `KeyError` when the variable is unset. In compose files, `${JWT_SECRET:?JWT_SECRET must be set}` stops with an error instead of using a default. If the literal was ever used as a real secret, rotate it as well.

## What the rule cannot see

- An empty fallback (`|| ''`), and a fallback chosen by a condition, as in `NODE_ENV === 'test' ? '...' : process.env.JWT_SECRET`.
- A fallback set on a later line, as in Go's `if secret == "" { secret = "..." }`. `HARD_KEY` usually catches that line instead.
- `${VAR-default}` without the colon.
- A fallback shorter than three characters. In shell and compose files the `-` of `:-` is counted, so two characters are enough there.
- Ruby's block form, `ENV.fetch('JWT_SECRET') { '...' }`. Only the two-argument form is matched.
- Variable names without one of the secret words, and in code names that spell the word in lower case, such as `process.env.jwtSecret`. In shell and compose files the list is shorter: `${APP_KEY:-...}` and `${ENCRYPTION_KEY:-...}` are not matched.

## References

- [Docker Compose: interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [CWE-1188: Initialization of a Resource with an Insecure Default](https://cwe.mitre.org/data/definitions/1188.html)
