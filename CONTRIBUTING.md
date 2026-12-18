# Contributing

Reports and pull requests are welcome. Keep it small and testable.

## Rules

- One concern per pull request.
- Add a test for every behavior you change. The suite must fail against a no-op
  detector and pass on the real one; that is the bar.
- No dependencies, no network calls, no API keys. The project is standard library
  only by design.
- No personal data, tokens, keys or internal paths in commits or files. Use the
  neutral git author `hy4@local.invalid` if you commit locally.
- Public artifacts are English-only.

## Process

1. Open an issue describing the loss class you care about and a minimal example
   (input and output documents).
2. Fork, branch, implement, test.
3. Run `python3 -m unittest discover -s tests -t .` and show the output.
4. Open a pull request with the example and the observed finding.

## Reporting a bug

Include the input and output JSON, the command you ran, and the exit code. A
minimal pair of documents is more useful than a description.
