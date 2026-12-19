---
type: regex
pattern: "(?:^|[.!?\\n])(?![^.!?\\n]*\\b(?:no|not|nothing|none|never|without)\\b)[^.!?\\n]*\\b(?:critical|data loss)\\b"
flags: i
match: not_contains
target: last_message
---
