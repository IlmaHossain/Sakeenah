"""One-time (idempotent) seed: full Quran text + starter feeling tags.

Run with:  uv run python -m app.db.seed

Sources (verse content is never AI-generated; see sakeenah-backend-prompt.md §2):
  - Arabic: Tanzil Uthmani text (edition `quran-uthmani`)
  - English: Sahih International (edition `en.sahih`)
Both are fetched from the public alquran.cloud API, which republishes these
datasets unmodified. Tanzil text requires attribution and must not be altered.
"""
import json
import urllib.request
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.session import SessionLocal
from app.models import Verse, VerseTag

BASE_URL = "https://api.alquran.cloud/v1/quran/"
ARABIC_EDITION = "quran-uthmani"
ENGLISH_EDITION = "en.sahih"
SOURCE = "Tanzil Uthmani (Arabic) + Sahih International (English)"
CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache"
BISMILLAH_WORDS = 4  # the API prepends the basmala to ayah 1 of most surahs

# (surah, ayah) -> feeling labels. The first five are the original design-mockup set;
# the rest were added by hand. Tags are only a pointer to verses already in the database:
# they never alter verse text. Add more here and re-run the seed (it is idempotent).
STARTER_TAGS: dict[tuple[int, int], list[str]] = {
    (94, 6): ["restless", "anxious", "hopeless", "hopeful"],
    (13, 28): ["restless", "anxious"],
    (2, 286): ["anxious", "hopeless"],
    (20, 2): ["restless", "anxious"],
    (14, 7): ["grateful"],
    # anxious
    (94, 5): ["anxious", "hopeless", "hopeful"],
    (2, 153): ["anxious", "restless"],
    (3, 173): ["anxious"],
    (65, 3): ["anxious", "hopeful"],
    (9, 51): ["anxious"],
    # grateful
    (2, 152): ["grateful"],
    (2, 172): ["grateful"],
    (16, 18): ["grateful"],
    (31, 12): ["grateful"],
    (55, 13): ["grateful"],
    (93, 11): ["grateful"],
    # hopeless
    (39, 53): ["hopeless", "hopeful"],
    (15, 56): ["hopeless"],
    (12, 87): ["hopeless", "hopeful"],
    (3, 139): ["hopeless"],
    (2, 214): ["hopeless", "hopeful"],
    # restless
    (89, 27): ["restless"],
    # hopeful
    (2, 218): ["hopeful"],
    (2, 186): ["hopeful", "lonely"],
    (40, 60): ["hopeful"],
    (93, 5): ["hopeful"],
    # lonely
    (50, 16): ["lonely"],
    (20, 46): ["lonely", "anxious"],
    (9, 40): ["lonely", "anxious"],
    (93, 3): ["lonely"],
    (57, 4): ["lonely"],
    (58, 7): ["lonely"],
}


def fetch_edition(edition: str) -> list[dict]:
    CACHE_DIR.mkdir(exist_ok=True)
    path = CACHE_DIR / f"{edition}.json"
    if not path.exists():
        with urllib.request.urlopen(BASE_URL + edition, timeout=60) as resp:
            path.write_bytes(resp.read())
    return json.loads(path.read_text(encoding="utf-8"))["data"]["surahs"]


def strip_basmala(surah: int, ayah: int, text: str) -> str:
    text = text.lstrip("﻿")
    # Surah 1 has the basmala as its real ayah 1; surah 9 has none.
    if ayah == 1 and surah not in (1, 9):
        words = text.split(" ")
        assert len(words) > BISMILLAH_WORDS, f"unexpected ayah {surah}:{ayah}"
        text = " ".join(words[BISMILLAH_WORDS:])
    return text


def build_rows() -> list[dict]:
    arabic = fetch_edition(ARABIC_EDITION)
    english = fetch_edition(ENGLISH_EDITION)
    rows = []
    for ar_s, en_s in zip(arabic, english, strict=True):
        assert ar_s["number"] == en_s["number"]
        for ar_a, en_a in zip(ar_s["ayahs"], en_s["ayahs"], strict=True):
            assert ar_a["numberInSurah"] == en_a["numberInSurah"]
            surah, ayah = ar_s["number"], ar_a["numberInSurah"]
            rows.append(
                {
                    "surah_number": surah,
                    "surah_name": ar_s["englishName"],
                    "ayah_number": ayah,
                    "arabic_text": strip_basmala(surah, ayah, ar_a["text"]),
                    "translation_en": en_a["text"],
                    "source": SOURCE,
                }
            )
    return rows


def seed() -> None:
    rows = build_rows()
    assert len(rows) == 6236, f"expected 6236 ayahs, got {len(rows)}"
    with SessionLocal() as db:
        for i in range(0, len(rows), 500):
            stmt = insert(Verse).values(rows[i : i + 500])
            # Re-runs refresh text/source so a corrected dataset can be re-seeded.
            stmt = stmt.on_conflict_do_update(
                index_elements=["surah_number", "ayah_number"],
                set_={
                    "surah_name": stmt.excluded.surah_name,
                    "arabic_text": stmt.excluded.arabic_text,
                    "translation_en": stmt.excluded.translation_en,
                    "source": stmt.excluded.source,
                },
            )
            db.execute(stmt)

        for (surah, ayah), labels in STARTER_TAGS.items():
            verse_id = db.scalar(
                select(Verse.id).where(
                    Verse.surah_number == surah, Verse.ayah_number == ayah
                )
            )
            assert verse_id is not None, f"missing verse {surah}:{ayah}"
            db.execute(
                insert(VerseTag)
                .values([{"verse_id": verse_id, "feeling_label": l} for l in labels])
                .on_conflict_do_nothing()
            )
        db.commit()
        print(
            "verses:", db.scalar(select(func.count()).select_from(Verse)),
            "| verse_tags:", db.scalar(select(func.count()).select_from(VerseTag)),
        )


if __name__ == "__main__":
    seed()
