# Workflow — Full Pipeline

## Phase 0 — Intake Gate (BLOCKING)

See [`intake.md`](intake.md) for full rules.

Before any other phase, verify FOUR required inputs:
1. **Destination** — country / city / area / route
2. **Stop plan** — how many different places to go and stay in, in travel order,
   with nights per stop. **Always ask, even if the destination was given.**
3. **Dates + duration** — start date OR window AND nights/days. Nights across
   stops must sum to the total.
4. **Traveler nationality** — passport country (always ask, never assume)

If any missing → call AskUserQuestion → wait. Do NOT proceed to Phase 1.

A destination that names two places ("Ipoh and Penang") does **not** answer the
stop question — it may be one base with day trips or two bases. Ask.

For multi-stop trips, `metadata.stops[]` is the ordered source of truth; each
stop carries its own dates, nights, and `base_hotel_area`.

If user provided a source doc, parse it AFTER intake completion (the doc may already supply some of the three — but always verify nationality explicitly).

## Phase 1 — Author data.json

Two paths. Both end with a fully-populated `trips/<slug>/data.json` conforming to [`../templates/trip_data.schema.json`](../templates/trip_data.schema.json).

**Path A — Source doc supplied:**
1. **Verify source doc** exists and readable. Convert .doc → .docx via LibreOffice if needed.
2. **Extract text** via `python-docx` paragraph iteration. Preserve heading levels.
3. **Extract tables** if any (some sources embed prices/schedules in tables).
4. **Map** extracted content into the JSON schema. Fill schema gaps from Claude knowledge + Web search.

**Path B — No source doc (staged synthesizer):**

Six sequential authoring stages. Each stage: read the corresponding `references/synth_prompts/0N_<name>.md` template + `references/learnings.md`, write the relevant blocks to `trips/<slug>/data.json`, then run:

```text
python .claude/skills/itinerary-builder/scripts/synthesize.py --slug <slug> --stage <N>
```

If the validator prints errors, patch `data.json` and re-run the same stage. Iterate until pass. Then move to stage N+1.

Stages:

1. **`01_metadata_visa.md`** — `metadata{}` (including `stops[]` for multi-stop) + `visa{}` (passport-specific, sourced)
2. **`02_places.md`** — `places[]` 15-25 entries, each tagged with its `stop`; runner auto-geocodes (Nominatim, cached) + probes Wikipedia for each `wiki_title`
3. **`03_hotels_pricing_budget.md`** — `hotels[]` grouped per stop, `activity_pricing[]`, `budget{}`
4. **`04_v1_itinerary.md`** — `itinerary.v1_standard` with full per-row time/km/min/cost and a transfer row between stops
5. **`05_v2_v3_derive.md`** — `itinerary.v2_relaxed` + `itinerary.v3_weather` derived from v1
6. **`06_ancillary.md`** — `risk_flags`, `booking_timeline`, `practical_info`, `checklist`, `hidden_gems_categorized`, `v1_v2_compare`, `weather_plan_b`, `maps`, etc. Stage runner auto-derives `distance_matrix` + `weather_plan_b.indoor_bank`. Full strict schema enforced.

After stage 6:

```text
python .claude/skills/itinerary-builder/scripts/synthesize.py --slug <slug> --stage final
```

Runs strict schema check, then writes the fact-validation checklist (`validate_prompts.md`) and the pending list (`unvalidated.md`) to `trips/<slug>/`. Validation itself is performed by Claude via the MCP `second_opinion` tools (non-blocking); write confirmed values back into `data.json`. On pass, snapshots `data.json` to `runs/<run_id>/data.snapshot.json`.

Then proceed to Phase 6 (images / maps / workbook / docx) via `run_all.py`.

Expect 800-1500 lines for a 5-day trip across all stages combined. The staged structure prevents schema drift and keeps each phase resumable.

**In both paths:**
1. **Detect language** of place names (Vietnamese, Thai, Japanese diacritics common). Store both native + ASCII fallback for image search.
2. **Re-confirm metadata** populated — pax count, base hotel area, airline if known.
3. **Validate via build_workbook.py date guard** before fetching images — fail fast on schema gaps.

## Phase 2 — Fact Validation (with timeout/fallback)

For each high-stakes claim, send to Ollama `second_opinion`:
- **Visa rule** for the traveler's passport + destination (number of days, e-visa requirement)
- **Currency rate** (recheck against XE / OANDA at build time)
- **Power plug type** for destination
- **Weather profile** for travel dates
- **Bridge/event schedules** that are time-locked (e.g. Dragon Bridge Fri/Sat/Sun)
- **Airport buffer** for the operating airline at the destination airport
- **Major attraction pricing** (current vs draft-stated)

`scripts/validate_facts.py` writes the checklist; the actual calls are made by Claude:
- `validate_facts.py` emits `validate_prompts.md` and lists pending facts in `trips/<slug>/unvalidated.md`
- Claude sends each prompt to the MCP `second_opinion` tool with a 60-second per-call timeout
- Models tried in order: `deepseek-pro` → `deepseek-flash` → `glm` → `minimax` → rule-based
- On every timeout/error, keep the entry in `unvalidated.md` and continue — never block the pipeline

## Phase 3 — Enhancement Rules

Apply rules from [`enhancement_rules.md`](enhancement_rules.md) to the parsed itinerary:
- Single-hotel base if trip ≤ 7 days
- Add distance + travel-time columns to every itinerary row
- Verify airport buffer ≥ airline recommendation
- Convert per-line transport+ticket into pick-ONE-bundle rows (see [`pricing_pattern.md`](pricing_pattern.md))
- Flag risk-heavy combinations (full-day outdoor + late nightlife = fatigue risk)

## Phase 4 — Variant Generation

See [`variant_transforms.md`](variant_transforms.md). Three variants by default:
- **v1 standard** — source doc enhanced; original places kept; corrections applied
- **v2 relaxed less-touristy** — apply substitution table; lift starts by 30–60 min; cap active hours per day
- **v3 bad-weather Plan B** — **always emitted** (arid destinations need heat/dust/sandstorm refuges). The destination's `weather_risk` only picks the decision-tree threshold profile, never whether v3 exists.

## Phase 5 — Hidden Gems & Comparison

Pull 20–30 alternative POIs from local-knowledge sources (Wikivoyage, local tourism boards). Group by category: nature, beaches, food, coffee, culture, wellness. Score each on tourist-density (low/med/high) and include in the "Hidden Gems & Swaps" workbook sheet.

## Phase 6 — Image & Map Assets

1. Fetch a hero photo for every named POI (Phase 1 extraction) — see [`image_sourcing.md`](image_sourcing.md)
2. Normalise every fetched image via PIL (`scripts/normalize_images.py`) — python-docx is strict about JPEG markers
3. Render two maps via `scripts/build_map.py`:
   - **Regional** at zoom 10 — day-trip targets
   - **City close-up** at zoom 12 — local sights
4. Labels positioned via NE/NW/SE/SW/E/W/N/S + extended NEE/SEE/NWW/SWW offsets when crowded

## Phase 7 — Workbook Assembly

`scripts/build_workbook.py` reads `trips/<slug>/data.json` and emits sheets per [`sheet_schemas.md`](sheet_schemas.md).

**Critical:**
- Use Arial font everywhere
- All amounts in VND-equivalent local currency; SGD/USD via formula referencing rate cell ($B$3 on Budget sheet)
- Day-total formulas via `SUM(start:end)` not hard-coded
- Bundle pricing rows: include a 5-cell warning at top of sheet — "DO NOT sum across paths"

## Phase 8 — Word Doc Assembly

`scripts/build_docx.py` reads same JSON + image dir. Structure:
1. Title page with hero photo
2. Regional map + city close-up map
3. Iconic sights (one entry per major POI: heading + photo + description + hyperlinks)
4. Hidden gems
5. Food
6. Spas
7. Nightlife
8. Accommodation
9. Practical links (booking, government, weather, tourism, apps)

Every entry has Google Maps + Wikipedia + official site hyperlinks where available.

## Phase 9 — Verification

1. Workbook: verify formulas by loading via openpyxl and inspecting formula strings (the workbook sets `fullCalcOnLoad` so Excel recalculates on open)
2. Word doc: ensure no UnrecognizedImageError by re-saving each image via PIL beforehand
3. Open both in target apps (Excel + Word) — sanity check on Windows requires manual look

## Phase 10 — Delivery

Output to:
- `trips/<slug>/<slug>_Booking_Strategy.xlsx`
- `trips/<slug>/<slug>_Trip_Guide.docx`
- Copy to user `Downloads/` for convenience
- Print clickable file:// links in response

Report any `unvalidated.md` items at the end of the response so user knows what to verify manually.

## Phase 10.5 — Feedback capture (NEW, optional)

After workbook + Word doc are delivered, prompt the user:

> "Trip rendered. Anything good/bad to capture for future runs?
>
> - What worked well?
> - What was thin or wrong?
> - Specific places or sections that needed manual fix?"

Use `AskUserQuestion` with a single open-ended question. User may skip.

If a reply is given, write it verbatim to `runs/<run_id>/feedback.md`. The RunLogger will mark `feedback_captured: true` in `manifest.json`. Periodically run `python scripts/synthesize.py --stage learn` to surface candidate `references/learnings.md` entries from recent feedback; review in chat with Claude before appending.

The `learnings.md` file is read by every synth-prompt at every stage. That's the entire self-improvement loop.
