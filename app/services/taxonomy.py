"""The v1 feeling taxonomy. Keep in sync with the Flutter app's feeling chips.

Chip taps send exactly one of these words; the AI is constrained to answer with one of them.
"""

FEELING_TAXONOMY: list[str] = [
    "anxious",
    "grateful",
    "hopeless",
    "restless",
    "hopeful",
    "lonely",
]
