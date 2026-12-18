# PAIN - silent content loss with no error

Four public issues, three distinct repositories, all describing the same failure:
data changes or disappears in processing and nothing raises.

## 1. langchain-ai/langchain #39900 - "core: `MarkdownListOutputParser` silently drops `+` bullet items"
- URL: https://github.com/langchain-ai/langchain/issues/39900
- Created: 2026-08-25 | Comments: 19 | State: open
- Issue title (the reporter's own wording): "core: `MarkdownListOutputParser` silently drops `+` bullet items"
- Comment by adiarora06 (2026-08-30): "any line starting with `+ ` is simply never matched - it's dropped with no error or warning, exactly as described in the issue."
- Comment by dlwldn30 (2026-08-30): "the failure is not always an empty list. On a mixed list the parse partially succeeds and one item disappears silently." Reproduced: `- apple` / `* banana` / `+ cherry` parses to `['apple', 'banana']`.

## 2. n8n-io/n8n #43713 - "HTTP Request node (v3+) re-decodes valid UTF-8 JSON responses as GB18030 when the text contains Latin-1 range characters"
- URL: https://github.com/n8n-io/n8n/issues/43713
- Created: 2026-11-12 | Comments: 14 | State: open
- Comment by xka0085-byte (2026-12-10): "No error, just mojibake. The run reports success, the JSON parses, and every accented character in every field is mangled because a single guillemet flipped the decoder to GB18030."

## 3. openai/codex #28058 - "Regression: encrypted MultiAgentV2 messages remove readable task audit trail"
- URL: https://github.com/openai/codex/issues/28058
- Created: 2026-06-13 | Comments: 49 | State: open
- Comment by ignatremizov (2026-07-15): "users can see that an agent exists and what status it has, but not what it was asked to do anymore at all."
- Same thread (2026-06-13): "we don't want to build Skynet and then be unable to audit what it's doing."

## 4. langchain-ai/langchain #31802 - "`EvaluationResult.feedback_config` silently drops unknown or partial dict fields without error"
- URL: https://github.com/langchain-ai/langchain/issues/31802
- Created: 2025-07-01 | Comments: 44 | State: open
- Issue title (the reporter's own wording): "`EvaluationResult.feedback_config` silently drops unknown or partial dict fields without error"

## The pain, in one sentence

Content is lost or mangled with no error anywhere: list items "are dropped with no
error or warning", a run "reports success" while text is mangled, and delegated task
text becomes unreadable, so what a pipeline produced is not what came out.

## Why this repo exists and what it is not

Each upstream project needs its own fix (a regex character class, a decode order, an
audit field). This repo does not patch them. It gives a pipeline a cheap gate that
compares what went in with what came out and refuses to stay quiet about the
difference, so the loss is visible at the boundary instead of invisible downstream.
