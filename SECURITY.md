# Security policy

## Reporting a vulnerability

Do not open a public issue. Use **Security → Report a vulnerability** in this repository
if it is offered to you; otherwise contact a maintainer of the
[lauren-framework](https://github.com/lauren-framework) organisation privately. Say what
an attacker can do, which version you used, and how to reproduce it.

Fixes are made on the latest release only.

## Not this project

The `lauren-logging` project on PyPI is held by an unrelated party. It is not built from
this repository, and we can neither review nor fix it.

## What the package protects against, and what it does not

- Text backends escape control characters, so logged input cannot forge a line or control
  a terminal. A backend you write yourself has to do the same.
- `RedactSecrets` masks values by field name and by shape. It cannot recognise a secret
  with neither, it only sees what is on the record when it runs, and it is not part of a
  `LoggingConfig` unless you add it or use `LoggingConfig.for_production()`.
- Inbound request ids are restricted to a safe alphabet, but a client can still choose its
  id. Do not use it for authorisation or as a unique key.
- Log files are created with the process's default permissions (umask).
