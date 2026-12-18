# Security

## Scope

`silent-loss-guard` is a local, offline CLI and library. It reads files you point
it at and prints a report. It has no network access, no telemetry, and no secrets.

## Reporting

Do not open a public issue for a security report. Open a private advisory or contact
the maintainer directly with a minimal reproduction.

## Hardening expectations

- The tool never executes the input documents and never evaluates them.
- JSON parsing is bounded by the file size you supply; run it on inputs you trust or
  on controlled sizes.
- Recursion depth is bounded by Python's limit; a deeply nested document exits `2`
  instead of crashing the process.
- No credentials are read, written or logged.

## Dependency surface

Standard library only. There are no third-party runtime dependencies and no
packaging hooks that execute code at install time.
