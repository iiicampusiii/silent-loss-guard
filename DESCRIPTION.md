# DESCRIPTION.md

## About text

Report silent content loss in JSON pipelines: dropped keys, shortened lists, coerced
types and mojibake surface with a path and a non-zero exit instead of hiding.

## Topics

`json`, `data-quality`, `testing`, `cli`, `standard-library`, `encoding`, `mojibake`,
`regression`, `python`, `developer-tools`

## Pain targeted

Silent content loss in data pipelines: list items dropped, keys removed, values
coerced, or text decoded with the wrong charset, all while the run still reports
success. See evidence/PAIN.md for the public issues and exact quotes.

## Install

Python 3.9+, standard library only.

```bash
python3 -m lossguard diff before.json after.json
python3 -m lossguard scan payload.json
```

Exit codes: 0 clean, 1 blocking loss or damage, 2 unreadable input.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

23 tests; the suite fails against a no-op detector and passes on the real one.
