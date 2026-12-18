# silent-loss-guard

Data that passes through a pipeline often comes back changed and still reports success: a list item dropped, a key removed, a number coerced, a UTF-8 payload decoded as the wrong charset. `silent-loss-guard` compares what went in with what came out and reports every difference it can classify, with a path and a severity, before the bad value reaches a user or a database.

It does not patch LangChain, n8n or Codex. It makes the loss visible at the boundary.

## Problem

Four public issues describe the same failure: content is lost or mangled with no error.

- [langchain #39900](https://github.com/langchain-ai/langchain/issues/39900) - `+` bullet items are silently dropped; a mixed list loses one item silently.
- [n8n #43713](https://github.com/n8n-io/n8n/issues/43713) - a run "reports success" while every accented character is mangled by a wrong charset decode.
- [codex #28058](https://github.com/openai/codex/issues/28058) - delegated task text becomes unreadable, so a parent "can see that an agent exists and what status it has, but not what it was asked to do anymore at all".
- [langchain #31802](https://github.com/langchain-ai/langchain/issues/31802) - unknown or partial config fields are dropped without error.

Full quotes, dates and comment counts: [evidence/PAIN.md](evidence/PAIN.md).

## What it does

- `key_removed` - a key present in the input is missing from the output.
- `list_shortened` - the output list is shorter, with the number of absent items.
- `type_changed` / `value_changed` - scalars changed type or value. A plain numeric round-trip (`3` -> `"3"`) is a warning; leading-zero coercion (`123` -> `"00123"`) is a loss.
- `replacement_char` - U+FFFD replacement characters, the sign of a failed decode.
- `mojibake` - text that looks like a UTF-8 string decoded with the wrong single-byte charset; the likely original is included.
- `key_added` / `list_grew` - output gained data. Warnings, never losses, so honest enrichment is not punished.

`scan` checks a single document with no baseline and flags the same damage signals.

## Install and use

Python 3.9+ standard library only. No dependencies, no network, no API keys.

```bash
python3 -m lossguard diff before.json after.json
python3 -m lossguard scan payload.json
python3 -m lossguard diff before.json after.json --json
```

Exit codes: `0` clean, `1` blocking loss or damage, `2` unreadable or invalid input.

Example:

```console
$ python3 -m lossguard diff before.json after.json
LOSS    key_removed        b: key 'b' is present in the input and missing in the output
$ echo $?
1
```

## Verify

```bash
python3 -m unittest discover -s tests -t .
```

23 tests. The suite fails against a no-op detector (16 failures, exit 1) and passes against the real one (exit 0). See [evidence/tests.txt](evidence/tests.txt), [evidence/red-run.txt](evidence/red-run.txt) and [evidence/green-run.txt](evidence/green-run.txt).

## How it decides

`repair_mojibake` tries the two single-byte mappings that produce the common artifacts (`latin-1`, `cp1252`), re-encodes and decodes as UTF-8, and accepts a candidate only when it differs from the input and contains no U+FFFD. Legitimate accented text such as `café` or `Montréal` is not flagged, because its bytes cannot be re-decoded as UTF-8. That claim is covered by a test.

Lists of different lengths are compared as multisets, so a prepend or a middle insert is growth, not loss, while a real drop is still reported. Object keys are inspected too, because a mangled key is a loss even when its value looks unchanged.

## What it does not do

- It does not recover data that is already gone, and it does not patch the upstream cause.
- It needs the original document to compare against; it cannot infer intent.
- A list that legitimately shrinks (a filter, a pagination window) is reported as a loss. There is no built-in allowlist; the caller decides what to do with the report.
- It understands JSON, not arbitrary binary formats or non-UTF-8 encodings. Unsupported input exits `2`.
- It is not a general diff tool: objects are unordered, arrays are positional when lengths match.

## License

MIT. Built by iiicamposiii.
