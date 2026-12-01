# Counting V2.1

Base: Counting V2.0.1 (PR #73, `ed07107`), no special event modes.

## Languages

Whole number words from 0 to 2,000; existing decimal digits, binary, and
mathematical expressions keep their previous limits. Inputs must be whole words,
not mixed word arithmetic. `/count help` lists all 75 languages. `/test` can
check a spelling privately. `/count current` privately shows the
last accepted count and next expected number using one read-only
query on demand; no extra per-count database writes. No language prefixes are
supported. Conflicting new spellings are not counted; use a different spelling or
digits. Calculator syntax and existing V2 spellings retain their original
meaning. The parser is exact, not fuzzy. Common English conversational collisions and short ASCII foreign number words are accepted only when they are a legal next count (or a forgiven duplicate); otherwise the message is deleted as chat. This intentionally sacrifices wrong-count penalties for those words rather than guessing intent. An accidental chat word can still advance the correct next count. Longer unambiguous number words retain normal reset behavior.

75 languages: Chinese, Japanese, Korean, Vietnamese, Thai, Indonesian, Malay,
Filipino, Burmese, Khmer, Hindi, Tamil, English, Spanish, French, German,
Italian, Portuguese, Dutch, Russian, Ukrainian, Polish, Greek, Czech, Slovak,
Romanian, Hungarian, Finnish, Swedish, Norwegian, Danish, Bulgarian, Arabic,
Persian, Hebrew, Turkish, Azerbaijani, Kazakh, Swahili, Afrikaans, Amharic,
Esperanto, Catalan, Estonian, Latvian, Lithuanian, Croatian, Nepali, Armenian,
Marathi, Urdu, Bengali, Punjabi, Gujarati, Telugu, Kannada, Malayalam, Georgian, Icelandic, Serbian, Bosnian, Slovenian, Albanian, Macedonian, Irish, Welsh, Luxembourgish, Maltese, Faroese, Kyrgyz, Belarusian, Uzbek, Mongolian, Galician, and Basque.

Additional selected forms: Japanese kana and romaji, Chinese Pinyin (marked,
unmarked, tone-numbered), Korean Sino-Korean and native 1–99 with romanization,
Hindi romanization, Arabic/Russian/Ukrainian transliteration, some Marathi
romanization, modern Filipino spellings, and common accent/orthography variants.
All Unicode decimal digits remain available independent of this list. Regional,
inflected and alternate romanizations are not exhaustive. The Indic additions support standard written forms; Urdu includes selected Roman spellings. Punjabi uses Gurmukhi, Serbian supports Latin and Cyrillic, Uzbek supports Latin, and Welsh uses decimal counting. Shahmukhi and additional regional/romanized variants are not exhaustive.

Canonical tables are generated offline using ICU 76 and curated rules; Marathi and additional aliases are rule-based. The new Indic vocabulary references AI4Bharat (MIT; see counting-indic-license.txt). See `tools/generate_counting_locale_data.py` and the
license in `src/utils/counting_locale_data.py`. Generated table round trips test
parser coverage, not native-speaker linguistic accuracy. Runtime does not
require ICU, a translation API, or a network call. Canonical words are stored in
compressed per-language data; the combined dictionary is warmed at cog startup.
A bounded four-language canonical cache is used when accessing the offline tables.

## Counting and data

- Duplicate grace: two different users submitting the same accepted value within
  1,000 ms of the original message time are forgiven (`↩️`); no progress, stats,
  roll, or grace extension. Recent history is bounded at 64 accepted messages.
  Resets and moderator restores clear the grace window. Wrong values outside
  the window and same-user repeats retain the original reset behavior, except chat-like words and an exact resend of the latest accepted count by its author when its confirmation is missing/pending. The latter exception is in-memory and does not survive restarts.
- `/count leaderboard`: public correct counts and accuracy, ten per page, with the requesting player’s overall rank. Page and rank use one snapshot; cache keys include the requester.
- `/count stats`: personal correct counts, resets, highest value, accuracy among
  committed correct/reset attempts, and number of encounters. Invalid inputs and
  forgiven duplicates are excluded.
- Encounter counts by tier, including the Pirate Token, remain stored internally.
  The original encounter probability weights are unchanged. Rewards are rolled
  once and stored atomically with successful counts, even if feedback is skipped.
- Existing count/record fields are preserved. No backfill is attempted for counts
  or encounters before V2.1. No new collections or mandatory migration are needed.
- The `players` subdocument is deliberately excluded from hot-path reads; the
  count and player stats are written in one version-checked MongoDB update. Normal reads omit audit history and old snapshots, and writes send only changed fields; new participants use `$addToSet`. If a write acknowledgement is lost, a read checks the exact message ID/version before reporting success; if it cannot confirm the write, it does not retry blindly. The
  leaderboard aggregates only on demand. The existing privacy deletion command
  removes player records, participant IDs, grace history, last-user IDs and restore records by the erased moderator; arbitrary free-text reasons written by other moderators are not automatically redacted. The 15-second bounded leaderboard cache is invalidated on local privacy deletion. Requests that are throttled or exceed the query budget receive a private retry message.
- MongoDB's 16 MiB document limit applies to this embedded player map. Monitor
  growth as distinct participants accumulate; plan a migration before approaching
  the limit. Live MongoDB performance and command registration must be tested
  in `ap-test`. A production test must not use a fabricated encounter or reset
  the active counting streak.
- The worker limit is now configurable with `APBOT_MATH_MAX_WORKERS` (1 by default, maximum 2). This replaces the production-only override. The stdlib rational evaluator handles bounded simple arithmetic without spawning a subprocess; invalid syntax is rejected before SymPy is launched. Symbolic work is rate-limited to one admission per user per 8 seconds and a global 3-second cooldown after completion. Counting takes precedence over new symbolic `/test` requests, but cannot preempt one already running. Advanced work still runs in arrival order and can temporarily block state processing. Counting workers have a 2-second Linux CPU limit and a 3-second wall timeout; standalone tests retain the previous limits. The independent feedback queues prioritize resets over warnings and normal confirmations; stale confirmations can be skipped after 5 seconds.

## Validation

Run the full test suite and Mongo benchmark before deployment, with the test bot stopped:

```sh
python -m pytest -q
python tools/benchmark_counting_mongo.py --run
```

This benchmark uses only a UUID-named disposable collection in `ap-test` and reports actual BSON size, read/write p95, leaderboard time, and privacy-deletion behavior for 1k, 10k, and 50k synthetic players. It never writes to the real counting collection and attempts to drop its scratch collection on exit. Run only with a test connection that permits creating and deleting collections. If a connection/cleanup fails, use the printed scratch name to inspect or remove it. Measure CPU and RSS on the intended deployment host separately. Embedded player data remains atomic; a collection migration is deferred pending these measurements. Restore replays remain distinct accepted messages for statistics/rewards (no retroactive reward revocation).

Offline language audit: `python tools/export_counting_locale_data.py locale-review` exports TSVs with checksums for review; `python tools/generate_counting_locale_data.py --check` verifies reproducibility with ICU 76.1. Source license: https://github.com/unicode-org/icu/blob/release-76-1/LICENSE (Unicode-3.0). Regional aliases are curated, not exhaustive.


In `ap-test`, verify the
new slash commands, duplicate forgiveness, reset rules, restart persistence,
encounter probabilities, normal numerical input beyond 2,000, and bot CPU/RAM
under a burst of messages. Use a fresh test database/game for testing stats.

## Counting feedback

Accepted inputs use the usual best-effort ✅ confirmation regardless of format.
There are no custom numeric reactions, digit feedback workers or emoji setup
requirements. Use `/count current` for a private snapshot of the last accepted
count (0 if no active streak) and next expected number. The
command performs one projected read and never modifies game state. Existing
application emojis and locally generated manifests are not deleted by this change;
the manifest is no longer read and can be removed locally. Do not commit it.

## Additional arithmetic

`n!!` / `factorial2(n)` multiplies every other positive integer down from `n` (0–200); `n?` / `termial(n)` computes `n*(n+1)//2` (0–1 trillion). Bare decimal question-mark inputs are deleted if invalid or incorrect, to avoid accidental resets; explicit `termial(n)` and compound expressions retain the usual rules. Both use the bounded exact arithmetic path, with the same operations supported in symbolic expressions. `!!` is distinct from `(n!)!`; three or more consecutive exclamation marks are not supported. The existing result and intermediate size limits still apply.
