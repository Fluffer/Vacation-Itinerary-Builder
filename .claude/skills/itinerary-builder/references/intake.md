# Intake Gate — Required Inputs + Clarifying Pass

**This gate is mandatory on EVERY request** — including when the user already
states a destination, dates, and passport. Never jump straight to authoring
`data.json`. The skill always runs a short clarifying pass first, because the
shape of the trip (how many bases, what to skip, spend level) changes the whole
plan.

Two rounds maximum. Round 1 captures the four required inputs; Round 2 fills in
the stop plan when the trip has more than one place.

## The four required inputs

### 1. Destination (where)

Accept any of:
- Country (`Vietnam`, `Japan`, `Iceland`)
- City (`Tokyo`, `Lisbon`, `Da Nang`)
- Area / region (`central Vietnam`, `Hokkaido`, `Faroe Islands`, `Tuscany`)
- Multi-stop (`Ipoh + Penang`, `Bangkok + Chiang Mai`)

**If too broad to anchor a base hotel** (e.g. user says "Vietnam" or "Japan"),
ask for the sub-region and treat it as the candidate stop set:
- "Vietnam" → Hanoi+Halong / Da Nang+Hoi An / Saigon+Mekong / multi-city
- "Japan" → Tokyo / Kyoto+Osaka / Hokkaido / Okinawa / multi-city
- "Malaysia" → Kuala Lumpur / Penang / Ipoh+Penang / Borneo / multi-city

### 2. Stop plan (how many places, and how long in each) — ALWAYS ASK

This is the question that defines the trip. Ask it even when the user named a
destination, and even when the destination sounds like one city.

> **"How many different places do you want to go and stay in?"**

- **1 place** → single-base trip. Record `metadata.stops` with one entry.
- **2+ places** → multi-stop trip. Ask the names, the order, and the nights in
  each. `metadata.destination` becomes the route (e.g. `Ipoh → Penang`) and
  every stop gets its own `base_hotel_area`.

Rules:
- **Nights per stop must sum to the total trip nights.** If they don't, ask
  again — do not silently pad or trim.
- Stops are **overnight bases**, not day trips. "Day trip to Hoi An from Da
  Nang" is one stop; "2 nights Hoi An, 3 nights Da Nang" is two.
- Capture the **order of travel**. The middle stop may be a transit-thin town;
  that is a valid stop but flag it.
- If the user is unsure, propose a split based on arrival/departure airports and
  travel time, then let them confirm.
- **Do not ask about day trips as stops.** Only places they sleep in.

Example (Ipoh + Penang):
- `Ipoh` — 2 nights — base: Old Town / Ipoh Garden
- `Penang` — 3 nights — base: George Town (Chulia St / Lebuh Armenian)
- Route: `Ipoh → Penang`, 5 nights total.
- Travel leg: Ipoh → Penang ~2h by ETS train or ~2h15 by car.

### 3. Dates AND duration (when + how long)

Need BOTH halves:
- **Start date** — specific (`Aug 14 2026`) OR a window (`late October 2026`,
  `mid-Q2 2026`)
- **Duration** — nights or days (`5 days`, `1 week`, `10 nights`)

Common patterns:
- `"Aug 14–18, 2026"` → both present, derive 4 nights / 5 days
- `"5 days in August"` → ask for a start date OR resolve to "best week for weather"
- `"sometime next year"` → ask for season + duration

Once stops + nights are known, split the date range across stops in order:
`stops[0].dates_start = trip start`, each stop ends the night before the next
starts, last stop ends on `dates_end`.

### 4. Traveler nationality / passport (who)

**ALWAYS ASK. Never assume.** Critical for visa rules.

Single-pax case: capture the one passport.

Multi-pax mixed-passport case: capture all unique nationalities. The visa block
in the workbook lists rules per nationality — check **every** country on the
route, not just the first.

Common passports (offer as quick-pick options):
- Singapore (SG) — strong visa-free access
- Philippines (PH) — ASEAN bilaterals, often 21–30 days
- USA / Canada — e-visa common
- UK / EU — Schengen-or-equivalent
- Australia / NZ
- China / India — more restrictive

## Optional but useful (ask at most once each)

- **Origin city + airline** — needed for flight booking timeline + airport
  buffer rule. If unknown, default to "flexible" and skip the booking-timeline
  flight rows.
- **Pax count** — default 2 if the user says "we"; default 1 if "I". Confirm if
  ambiguous.
- **Budget level** — backpacker / mid-range / luxury. Tunes hotel tiers and the
  budget ranges; the 3 itinerary variants are still generated.
- **Must-see / must-avoid** — anchors the headline sights and excludes
  anything the traveler has already done or dislikes.
- **Source draft document** — if the user references one ("enhance this"), get
  the path.

## Question phrasing — AskUserQuestion calls

### Round 1 — always (up to 4 questions)

```text
[
  {
    "question": "Where do you want to go?",
    "header": "Destination",
    "options": [...sensible defaults if a hint is present...]
  },
  {
    "question": "How many different places do you want to go and stay in?",
    "header": "Stops",
    "options": [
      {"label": "1 place", "description": "One base for the whole trip"},
      {"label": "2 places", "description": "Split the trip between two overnight bases"},
      {"label": "3 places", "description": "Three overnight bases — expect a travel day between each"},
      {"label": "4+ places", "description": "I'll list them and the nights for each"}
    ]
  },
  {
    "question": "When and for how long?",
    "header": "Dates",
    "options": [
      {"label": "Specific dates (I'll type them)", "description": "..."},
      {"label": "Flexible — best weather window", "description": "..."},
      {"label": "Long weekend (3–4 days)", "description": "..."},
      {"label": "Week-long (5–7 days)", "description": "..."}
    ]
  },
  {
    "question": "Whose passport(s) will be traveling?",
    "header": "Passport",
    "multiSelect": true,
    "options": [
      {"label": "Singapore (SG)"},
      {"label": "Philippines (PH)"},
      {"label": "USA / Canada"},
      {"label": "UK / EU"}
    ]
  }
]
```

### Round 2 — only when the stop count is 2+

Ask for the ordered stop list and nights per stop. Use one free-form question
when the count is 2–3:

> **"Which places, in travel order, and how many nights in each? (e.g. Ipoh 2
> nights, Penang 3 nights)"**

For 4+ stops, ask in one message as a short numbered list. Then immediately
echo the split back for confirmation:

> "So: Ipoh 2 nights → Penang 3 nights, 5 nights total, arriving Penang on
> 2026-11-05 and flying home from Penang on 2026-11-10. Correct?"

Do not start authoring until the user confirms the stop split.

## After intake — derive remaining fields

Once destination + stops + dates + nationality are captured, derive:
- `slug` — short identifier `<route>-<year>` (e.g. `ipoh-penang-2026`)
- `metadata.destination` — single stop: the city; multi-stop: `Ipoh → Penang`
- `metadata.stops[]` — ordered list:
  ```json
  [
    {"name": "Ipoh", "country": "Malaysia", "dates_start": "2026-11-03",
     "dates_end": "2026-11-05", "nights": 2,
     "base_hotel_area": "Old Town / Ipoh Garden", "lat": 4.5975, "lon": 101.0901},
    {"name": "Penang", "country": "Malaysia", "dates_start": "2026-11-05",
     "dates_end": "2026-11-10", "nights": 5,
     "base_hotel_area": "George Town", "lat": 5.4141, "lon": 100.3288}
  ]
  ```
- `weather_risk` — lookup each stop + month in Köppen + storm-basin data; take
  the highest risk across stops
- `currency_code`, `power_plug`, `language` — destination defaults (check all
  stops; a multi-country route may need per-stop values)
- `base_hotel_area` — single-stop only; for multi-stop each stop carries its
  own. Keep the top-level field as a short summary only.
- `fx_rate_to_sgd` — current rate (validate via Ollama or fixed lookup)

Write all to `trips/<slug>/data.json` `metadata` block before continuing the
pipeline.

## Hard rule

**Do NOT call any build script until the intake gate is satisfied.** The
pipeline assumes `metadata.passport`, `metadata.dates_start`,
`metadata.dates_end`, `metadata.destination`, and (for multi-stop)
`metadata.stops` are all populated. Missing fields = silent bad output.

The stop plan is **not optional and not inferable**. If the user says "Malaysia"
or "Ipoh and Penang", still ask how many places they want to stay in — they may
want one base and day trips, or three bases. Never guess.
