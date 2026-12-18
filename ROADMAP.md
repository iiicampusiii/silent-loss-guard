# ROADMAP

## Shipped

- Diff two JSON documents and report key removal, list shrinkage, type/value changes,
  replacement characters and mojibake, with paths and severities.
- Single-document scan for encoding damage.
- CLI with human and JSON output and exit codes 0/1/2.
- 23 tests, including a red/green ledger proving the suite fails a no-op detector.

## Next, in order of value

1. Structural comparison for formats beyond JSON (JSONL, CSV headers) so the same
   gate can sit in front of more pipelines.
2. An opt-in allowlist for known-benign list trimming, with the allowlist recorded
   in the report instead of being silent.
3. A `--baseline` mode that keeps the original alongside the output so a pipeline
   can be checked without handing it two files.
4. More charset mappings for the mojibake heuristic, with a test per mapping and a
   clear statement of which false-positive classes remain.

## Non-goals

- Recovering data that is already gone.
- Patching upstream frameworks.
- Judging whether a transformation was semantically correct, only whether content
  survived.
