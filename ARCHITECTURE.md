# Silent loss guard - architecture

```mermaid
flowchart LR
    A[Input document] --> B[Transform<br/>upstream code]
    B --> C[Output document]
    D[Original document] --> E[lossguard.compare]
    C --> E
    E --> F{Findings?}
    F -->|none| G[Exit 0 - continue]
    F -->|loss or damage| H[Report with path<br/>Exit 1 - stop]
    F -->|warning only| I[Exit 0 - warn]
    J[Single document] --> K[lossguard.scan_damage]
    K --> H
    K --> G
    E --> L[JSON output<br/>--json]
```

## Modules

| Module | Responsibility |
| --- | --- |
| `lossguard.compare` | Recursive diff of two JSON documents. Emits `key_removed`, `list_shortened`, `type_changed`, `value_changed`, `replacement_char`, `mojibake`, and the non-blocking `key_added` / `list_grew` / numeric round-trip warnings. |
| `lossguard.scan_damage` | Single-document walk for encoding damage when no baseline exists. Inspects keys and values. |
| `lossguard.repair_mojibake` | Reinterprets text as latin-1/cp1252 and re-decodes as UTF-8; returns the likely original or `None`. |
| `lossguard._multiset_difference` | Order-independent item matching so list inserts are not reported as losses. |
| `lossguard.main` | CLI: argument parsing, JSON loading (BOM-tolerant), finding rendering, exit codes. |

## Data flow

1. Load both documents as JSON (`utf-8-sig` so a BOM does not fail).
2. Recurse in lockstep: objects by key, arrays positionally when lengths match, as multisets when they differ.
3. Classify each difference as `loss`, `damage` or `warning`.
4. Print human-readable lines or JSON, then exit `1` if any blocking finding exists, else `0`.
5. Any unreadable file, invalid JSON or processing failure exits `2` with a one-line message, never a traceback.

## Errors and limits

- Unsupported encodings (for example UTF-16) fail at load and exit `2`.
- Deeply nested input that exceeds the recursion limit exits `2` instead of crashing.
- The tool has no schema, no network access and no state.
