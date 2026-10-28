# Sakeenah — FastAPI Backend Build Prompt

Paste this whole file to Claude Code inside an empty (or freshly-created) backend project folder as your opening instruction. This is the companion to the Flutter frontend prompt — keep the API contract in sync with it.

## How to work through this prompt

Work through the build order in §13 **one numbered step at a time, not all at once.** After finishing a step:

1. Stop.
2. Summarize what you changed and which files it touched.
3. Tell me exactly how to verify it (a command to run, an endpoint to hit in `/docs`, a test to run).
4. Wait for me to confirm before starting the next numbered step — don't chain straight into it even if it seems obvious.

For the very first step (project scaffolding and architecture decisions), use Claude Code's **Plan Mode** — press `Shift+Tab` to cycle into it before you give the go-ahead — so the layer structure and architecture below get reviewed before any files are written. Once a plan's approved, switch back to normal mode (another `Shift+Tab`) so individual edits still ask for approval as you go.

## 1. What we're building

The backend for **Sakeenah**, an Islamic "find me a verse for my feeling" app. It authenticates users via Google, serves a handful of default verses, takes free-text (or a tapped feeling chip) and returns matching Quran verses using AI, and stores each user's favorite verses grouped by the feeling they were saved under.

## 2. The one rule that matters most: AI never writes scripture

The Arabic verse text and its translation must always come from a **verified, public-domain Quran source** that you load into the database yourself (e.g. the Tanzil.net Uthmani Arabic text plus a public-domain English translation such as Sahih International or The Clear Quran — check current licensing before picking one). **The AI model's job is only to decide which verses match a feeling, or to extract a feeling label from free text — it must never generate or alter the Arabic text or the translation itself.** This matters because this is religious text; accuracy is non-negotiable. Build the pipeline so it's structurally impossible for the AI's output to become the verse content — the AI should return verse **references/IDs** (and optionally a feeling label), and the actual text always comes back out of your own database by that ID.

## 3. Tech stack

- Python 3.11+, **FastAPI**, Uvicorn
- **PostgreSQL** + SQLAlchemy (or SQLModel) + Alembic for migrations. This can be local Postgres, Docker, or a hosted Postgres like **Supabase** — it's all the same engine underneath, so nothing else here changes. The one Supabase-specific thing to know: its connection string needs SSL — if a plain `postgresql://...` `DATABASE_URL` fails to connect, append `?sslmode=require` to it (or pass `connect_args={"sslmode": "require"}` to the SQLAlchemy engine).
- Pydantic v2 for request/response schemas
- `firebase-admin` (Python) to verify Firebase ID tokens server-side — simpler and more current than hand-verifying raw Google tokens against multiple OAuth client IDs
- Your own short-lived JWT (via `python-jose` or `pyjwt`) issued after Firebase verification, used as the API's own bearer token
- `httpx` (async) for calling the external AI providers
- `python-dotenv` for config; never commit real keys — ship a `.env.example`

## 4. Database schema (starting point — adjust as needed)

```
users
  id (uuid, pk)
  firebase_uid (text, unique)     -- the `uid` claim from the verified Firebase ID token
  email (text, unique)
  name (text)
  photo_url (text, nullable)
  created_at (timestamptz)

verses
  id (uuid, pk)
  surah_number (int)
  surah_name (text)
  ayah_number (int)
  arabic_text (text)
  translation_en (text)
  source (text)                   -- which dataset/translation this came from
  -- unique(surah_number, ayah_number)

verse_tags
  verse_id (fk -> verses.id)
  feeling_label (text)            -- e.g. "restless", "grateful"
  -- primary key (verse_id, feeling_label)

favorites
  id (uuid, pk)
  user_id (fk -> users.id)
  verse_id (fk -> verses.id)
  feeling_label (text, nullable)  -- null/"general" = saved from Home defaults, not a search
  saved_at (timestamptz)
  -- unique(user_id, verse_id, feeling_label)
```

## 5. v1 feeling taxonomy (keep this in sync with the frontend's chips)

`anxious, grateful, hopeless, restless, hopeful, lonely`

Treat this as extensible (new tags can be added to `verse_tags` later without a schema change), but use exactly these for the chip-driven searches in v1.

## 6. Seed script

Write a one-time script (`app/db/seed.py` or similar) that:
1. Loads the full Quran Arabic text + chosen translation from your chosen public-domain source into `verses` (all 6,236 ayahs is fine to import in full — it's just text).
2. Manually tags a **starter subset** (don't try to tag everything up front) with the taxonomy above. Use these five as your minimum starter set, matching the existing design mockups — feel free to add more:
   - Surah Al-Inshirah 94:6 → tags: `restless, anxious, hopeless` ("Indeed, with hardship comes ease.")
   - Surah Ar-Ra'd 13:28 → tags: `restless, anxious` ("Verily, in the remembrance of Allah do hearts find rest.")
   - Surah Al-Baqarah 2:286 → tags: `anxious, hopeless` ("Allah does not burden a soul beyond what it can bear.")
   - Surah Taha 20:2 → tags: `restless, anxious` ("We have not sent down the Qur'an to you to cause you distress.")
   - Surah Ibrahim 14:7 → tags: `grateful` ("If you are grateful, I will surely increase you [in favor].")

Design the search pipeline (§8) so it degrades gracefully for feelings/queries that fall outside the tagged subset (fall back to a broader text search over `translation_en`, or just return the closest tagged matches) rather than returning nothing.

## 7. Auth: `POST /auth/google`

- Body: `{ "idToken": "<Firebase ID token from the Flutter client, via FirebaseAuth.instance.currentUser.getIdToken()>" }` — note this is a **Firebase** ID token, not a raw Google one; Firebase already did the work of handling the Google sign-in and wrapping it.
- One-time setup: in the Firebase Console, go to Project Settings → Service Accounts → Generate new private key. This downloads a JSON file — store its path (or its base64-encoded contents) in an environment variable (e.g. `FIREBASE_SERVICE_ACCOUNT_KEY`), never commit it. Initialize `firebase_admin` with it once at app startup.
- Verify the token with `firebase_admin.auth.verify_id_token(id_token)`. This single call replaces manually checking signatures and audiences against several separate Google OAuth client IDs — Firebase already issued the token to a client it trusts.
- The verified token gives you `uid`, `email`, `name`, `picture`. Upsert the `users` row by `firebase_uid` (the `uid` claim).
- Issue your own JWT (reasonable expiry, e.g. a few hours for v1 — note refresh tokens as a future improvement, don't over-build this now).
- Response: `{ "accessToken": "...", "user": { "id", "name", "email", "photoUrl" } }`
- All endpoints below require `Authorization: Bearer <accessToken>`.

## Authorization — not the same thing as authentication

§7 covers *authentication* (proving who the user is). *Authorization* — making sure a logged-in user can only ever see or change **their own** data — needs to be an explicit, hard rule, not something left implied per-endpoint:

- Every protected route should depend on one reusable FastAPI dependency (e.g. `get_current_user`, in `core/security.py`) that decodes/verifies your own JWT and raises `401` if it's missing, malformed, or expired. Write this once; every route in `api/routes/` depends on it — don't repeat the check per-route.
- Row-level scoping happens **inside the query itself**, not as a check after fetching. `GET /favorites` and `POST /favorites` filter/attach by `current_user.id` directly in the repository call — there should be no code path where you fetch a row and *then* check whether it belongs to the current user; the query should only ever be able to return rows that already belong to them.
- For `DELETE /favorites/{id}` (and any future per-id lookup), if the id exists but belongs to someone else, return `404`, not `403`. That avoids confirming to a caller that a given id exists at all — the safer default when there's no reason anyone but the owner should ever learn that.
- There's no admin/role system needed for v1 — every user only ever touches their own rows, so "authorization" here really just means: **every single query that touches `favorites` or `users` is scoped to `current_user.id`, with zero exceptions.** Treat that as a hard rule when writing the repository layer, not a judgment call per endpoint.
- Add at least one `pytest` test that specifically proves this: create two users, have user A try to `DELETE` or fetch user B's favorite, and assert it fails (`404`) rather than succeeding. An authentication test alone (checking a valid token works) doesn't catch an authorization bug like this — you need a test that tries to cross the boundary between two different users.

## 8. Verse endpoints

### `GET /verses/default`
Return a small rotating/curated set (e.g. 3) of verses from the tagged seed set. No AI call needed — this can be a straightforward DB query (random or fixed curated list).

### `POST /verses/search`
- Body: `{ "text": "I'm feeling restless" }` (free text) **or** the chip taps the exact feeling word (e.g. `"restless"`) as `text` — handle both the same way.
- Pipeline:
  1. Call the AI (via the fallback chain in §9) with a prompt that asks it to classify the input into **one of the fixed taxonomy labels** from §5 (give it the list explicitly in the prompt, and ask for exactly one label back — this keeps the AI's output constrained and parseable, not free text).
  2. Query `verse_tags`/`verses` for verses matching that label.
  3. If fewer than ~3 matches, broaden with a simple text search over `translation_en`/`arabic_text` or just return what you have — never let the AI invent a verse to fill the gap.
  4. Return `{ "feelingLabel": "restless", "verses": [...] }`.
- The AI only ever sees/returns the feeling label (and maybe a confidence score) — it does not see or return verse text.

## 9. AI provider fallback chain (3 free providers)

Build one small abstraction, e.g.:

```python
class AiProvider:
    name: str
    async def classify_feeling(self, text: str, taxonomy: list[str]) -> str: ...
```

Implement it for three free-tier providers and try them in order, catching rate-limit (`429`)/quota/5xx errors and falling through to the next:

1. **Groq** (free tier, fast Llama models) — `GROQ_API_KEY`
2. **Google Gemini** (free tier, e.g. `gemini-1.5-flash` or current free-tier model) — `GEMINI_API_KEY`
3. **OpenRouter** (free-tier models, e.g. a `:free`-suffixed Llama model) — `OPENROUTER_API_KEY`

Check each provider's current free-tier model names and rate limits before hardcoding a model string — they change. Log which provider actually served each request (useful for debugging quota issues later). If all three fail, return a clear error to the client rather than a silent empty result — and consider a last-resort keyword-matching fallback (e.g. simple string matching against the taxonomy words) so search never fully breaks even if every AI provider is down.

## 10. Favorites endpoints

- `GET /favorites` → flat list of `{ id, verse, feelingLabel, savedAt }` for the current user (let the Flutter client group them by `feelingLabel`, treating `null` as "general").
- `POST /favorites` — body `{ "verseId": "...", "feelingLabel": "restless" | null }` → the created favorite (idempotent-ish: if it already exists for this user/verse/feeling, just return the existing row rather than erroring).
- `DELETE /favorites/{id}` → 204, only if it belongs to the current user.

## 11. Architecture — use a standard layered structure

Don't invent a custom architecture. Use the conventional FastAPI layering most production codebases converge on, with a one-directional dependency flow: **routes → services → repositories → models.** Nothing skips a layer (a route never touches the DB directly; a service never imports SQLAlchemy session internals directly — it goes through a repository).

- **Routes** (`api/routes/`): thin. Parse the request, call one service method, return the response. No business logic.
- **Services** (`services/`): the actual business logic — e.g. `verse_service.py` runs the "classify feeling → query tags → broaden if needed" pipeline from §8, calling the AI provider fallback chain and the repository layer. `auth_service.py` handles the Firebase-verify → upsert-user → issue-JWT flow from §7.
- **Repositories** (`repositories/`): the *only* layer that writes raw queries / touches SQLAlchemy sessions directly — one per entity (`UserRepository`, `VerseRepository`, `FavoriteRepository`).
- **Models** (`models/`): SQLAlchemy ORM classes, matching §4.
- **Schemas** (`schemas/`): Pydantic request/response shapes — kept separate from the ORM models.

```
app/
  main.py
  core/
    config.py          (env/settings)
    security.py        (JWT issue/verify, Firebase Admin SDK init + ID token verification)
  api/
    routes/
      auth.py
      verses.py
      favorites.py
  services/
    auth_service.py
    verse_service.py
    favorites_service.py
    ai_providers/
      base.py
      groq_provider.py
      gemini_provider.py
      openrouter_provider.py
      fallback.py        (tries them in order)
  repositories/
    user_repository.py
    verse_repository.py
    favorite_repository.py
  models/                (SQLAlchemy models)
  schemas/               (Pydantic request/response models)
  db/
    session.py
    seed.py
alembic/
tests/
.env.example
```

## 12. Non-functional requirements

- **CORS**: allow the Flutter web dev origin(s) explicitly (don't wildcard in anything resembling production).
- **Secrets**: `FIREBASE_SERVICE_ACCOUNT_KEY` (or a path to the downloaded JSON) plus the three AI provider keys all live in `.env`, never in code or git.
- Auto-generated docs at `/docs` (FastAPI gives you this for free — don't disable it in dev).
- Structured logging, especially around which AI provider served/failed a request.
- Basic `pytest` tests for `/auth/google` (with a mocked Firebase token verification) and `/verses/search` (with a **mocked** AI provider — tests must not depend on live API keys or network).
- A `Dockerfile` is nice to have for later deployment but not required to get started.

## 13. Build order

1. Project scaffold, DB models, Alembic migration, and the seed script with the five starter verses from §6.
2. `GET /verses/default` working end-to-end against the DB (no auth yet, to verify the data layer).
3. Firebase service account key downloaded and `firebase_admin` initialized, then auth (`POST /auth/google`, verifying the Firebase ID token) + JWT issuance; lock down the other endpoints behind it.
4. `/favorites` CRUD (pure DB, no AI).
5. `/verses/search` wired to a single AI provider first (pick the one you have a key for fastest).
6. Add the other two providers and the fallback logic; write tests with a mocked provider.
7. CORS, logging polish, `/docs` sanity check, and the pytest suite green.

If anything above is ambiguous once you're in the code, make a reasonable choice, note the assumption in a comment or commit message, and keep going rather than stopping to ask.
