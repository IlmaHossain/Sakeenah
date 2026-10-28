"""Last-resort classifier: plain keyword matching, no network.

Used only after every real AI provider has failed, so search keeps working during
provider outages. It raises AiProviderError when no keyword matches rather than guessing.
"""
import re

from app.services.ai_providers.base import AiProvider, AiProviderError

# Taxonomy words themselves always match; these are extra everyday cues per label.
_CUES: dict[str, set[str]] = {
    "anxious": {"anxious", "anxiety", "worried", "worry", "afraid", "fear", "scared", "panic", "nervous", "stress", "stressed", "overwhelmed"},
    "grateful": {"grateful", "thankful", "thanks", "thank", "blessed", "gratitude", "appreciate"},
    "hopeless": {"hopeless", "despair", "give", "defeated", "worthless", "pointless", "sad", "depressed", "broken"},
    "restless": {"restless", "unsettled", "agitated", "sleep", "racing", "uneasy", "tense"},
    "hopeful": {"hopeful", "hope", "optimistic", "looking", "forward", "better"},
    "lonely": {"lonely", "alone", "isolated", "nobody", "abandoned", "lonesome"},
}


class KeywordProvider(AiProvider):
    name = "keyword"

    async def classify_feeling(self, text: str, taxonomy: list[str]) -> str:
        words = set(re.findall(r"[a-z]+", text.lower()))
        scores = {
            label: len(words & _CUES.get(label, {label})) for label in taxonomy
        }
        best = max(scores.values(), default=0)
        if best == 0:
            raise AiProviderError("no keyword matched")
        # first label in taxonomy order wins ties (deterministic)
        return next(label for label in taxonomy if scores[label] == best)
