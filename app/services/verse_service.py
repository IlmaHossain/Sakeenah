"""Verse business logic: default verses for Home, and the search pipeline.

Search pipeline (the AI never produces verse content):
  1. classify the input into ONE taxonomy label (chip taps skip the AI call entirely)
  2. fetch verses tagged with that label from our own database
  3. if there are too few, broaden with a plain text search over the English translation;
     if still nothing, fall back to the curated tagged set
  4. return the label + verses, all read from the database by id
"""
import re

from app.models import Verse
from app.repositories.verse_repository import VerseRepository
from app.services.ai_providers.base import AiProvider
from app.services.taxonomy import FEELING_TAXONOMY

DEFAULT_VERSE_COUNT = 3
MIN_MATCHES = 3
MAX_RESULTS = 5
_STOPWORDS = {"feeling", "feel", "really", "very", "about", "today", "tonight", "because"}


class VerseService:
    def __init__(self, verses: VerseRepository, classifier: AiProvider | None = None):
        self.verses = verses
        self.classifier = classifier

    def get_default_verses(self) -> list[Verse]:
        return self.verses.random_tagged(DEFAULT_VERSE_COUNT)

    async def search(self, text: str) -> tuple[str, list[Verse]]:
        text = text.strip()
        label = await self._classify(text)
        results = self.verses.by_feeling(label, MAX_RESULTS)
        if len(results) < MIN_MATCHES:
            terms = [label] + [
                w for w in re.findall(r"[a-z]{5,}", text.lower()) if w not in _STOPWORDS
            ]
            extra = self.verses.search_translation(
                terms, [v.id for v in results], MAX_RESULTS - len(results)
            )
            results += extra
        if not results:
            # Nothing tagged or mentioned for this feeling yet: fall back to the curated set
            # rather than returning nothing (these are still real verses from our database).
            results = self.verses.random_tagged(MIN_MATCHES)
        return label, results

    async def _classify(self, text: str) -> str:
        chip = text.lower()
        if chip in FEELING_TAXONOMY:  # a chip tap: already a label, no AI call needed
            return chip
        if self.classifier is None:
            raise RuntimeError("no AI classifier configured")
        return await self.classifier.classify_feeling(text, FEELING_TAXONOMY)
