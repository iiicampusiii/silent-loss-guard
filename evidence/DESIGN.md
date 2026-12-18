# DESIGN - silent-loss-guard

## Problem
A transformation that drops keys, shortens lists, changes types or mis-decodes a
charset usually succeeds. The caller sees a valid-looking result. The loss surfaces
later, far from its cause, or never.

## What this project does
`lossguard` compares an input document with an output document and reports every
difference it can classify, with a JSON path:

- `key_removed` - a key present in the input is missing from the output (loss).
- `list_shortened` - the output list is shorter than the input list (loss), with the
  number of absent items.
- `type_changed` / `value_changed` - scalars changed type or value. A number turned
  into an equal numeric string is reported as a warning (JSON coercion is common);
  a string that lost content is a loss.
- `replacement_char` - the output contains U+FFFD, the classic sign of a failed decode.
- `mojibake` - the output looks like a UTF-8 string that was decoded with the wrong
  single-byte charset. The likely original is included in the message.
- `key_added` / `list_grew` - output gained data. Warnings, never losses, so honest
  enrichment is not punished.

`scan` checks one document with no baseline and flags the same damage signals, for
pipelines that only produce the output.

## What it explicitly does NOT do
- It does not patch LangChain, n8n or Codex, and it cannot recover data that is
  already gone. It reports; it does not repair the upstream cause.
- It does not know the intended schema. It compares two documents, so a pipeline
  must hand it the input it started from.
- It does not interpret a list that legitimately shrinks (a filter, a pagination
  window). Shortening is reported as a loss by default; the caller can decide what
  to do with the report. No automatic allowlist is baked in.
- It is not a general diff tool. It ignores ordering inside objects and reports
  positionally inside arrays, which is the shape of the losses described above.
- No paid services, no token spend at runtime, no network calls. Python standard
  library only.

## Why the fix is honest
The complaint is that silence is the failure mode. A tool that also stays silent
when it is unsure would repeat the bug. So: every finding carries a path and a
severity, the process exits non-zero when a blocking finding exists, and the tests
prove the suite fails against a detector that reports nothing (12 failures, exit 1)
and passes against the real one (15 tests, exit 0).

The mojibake heuristic is deliberately narrow: it tries the two single-byte
mappings that produce the common artifacts and accepts a candidate only when it
re-decodes as valid UTF-8 and differs from the input. Legitimate accented text
("café", "Montréal") is not flagged - covered by a test.
