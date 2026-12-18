# 02 — Mobile Design System and UX Specification

**Product:** Farm Loop
**Design direction:** calm agri-tech — trustworthy, legible in sunlight, farmer-first
**Languages:** English (en-IN), Hindi (hi-IN), Telugu (te-IN)
**Companion file:** [`design/tokens.json`](../design/tokens.json) — machine-readable tokens; this document is the human rationale.
**Status:** specification for coding agents. H0 screens are marked **[H0]**; the rest are target/H1.

---

## 1. Design principles

1. **Calm, not sterile.** Warm off-white surfaces, deep green anchors, water blue and soil amber as functional colours. No neon “smart farm” clichés, no glassmorphism, no dashboard noise.
2. **Answer the farmer’s first question in one glance.** “Is anything wrong, and what do I do?” comes before charts and totals.
3. **Sunlight and thumbs.** High contrast, large touch targets, one-handed primary actions, bold numbers with units, no tiny grey-on-grey text.
4. **Show uncertainty honestly.** “Estimated”, “Last updated 4 min ago”, “Sensor unavailable”, and “Demo data” are first-class visual states, not footnotes.
5. **Three scripts, one design.** Telugu and Devanagari are not afterthoughts. Layouts tolerate 1.3× text expansion; fonts are bundled; no text baked into images.
6. **Colour is never the only signal.** Every status has icon + text + colour. Charts use labels, bands, and patterns/shapes.
7. **Safety actions feel different from routine actions.** Running a pump takes a deliberate sheet with duration; stopping is one tap and always available; destructive or maintenance actions use explicit confirmation and stronger visual treatment.
8. **Motion explains, never decorates.** Short fades/slides; loop-flow animation only on Home and only when motion is enabled.

---

## 2. Brand identity

### 2.1 Name and mark

- **Name:** Farm Loop. Always two words, both capitalised. In Hindi/Telugu UI, “Farm Loop” remains the brand name in Latin script; explanatory copy is localized.
- **Mark concept:** a continuous line forming a stylised leaf and water drop that loops back on itself, with three small nodes (soil, water, fish). Single-colour mark works at 24 px; full-colour mark on a deep green tile. Do not draw a literal fish or complex farm scene in the app icon.
- **Working tagline:** “Every drop. Every loop.” Hindi/Telugu adaptations only after native review; do not machine-translate the tagline into the app bar.
- **Tone:** practical, respectful, calm, specific. A knowledgeable field officer, not a chatbot or a salesman.

### 2.2 App icon and splash

- Adaptive Android icon: foreground = loop-leaf mark in warm white on deep green `#0B6B4F`; background = deep green; monochrome layer = mark. No text in the icon.
- Splash: background `#F6F7F2`, centred mark + wordmark; no spinner longer than 2 s; if session validation takes longer, move to a skeleton screen rather than holding splash.

### 2.3 Illustration style

- 2 px rounded line work, flat fills using brand palette, simple isometric/“map view” for the Farm Loop diagram. Avoid photorealism and stock photos of Western farms.
- Empty states use a small 96–120 px loop illustration plus one concrete action. No sad-face characters.

---

## 3. Colour system

All values are in `design/tokens.json`. Implementation should map these to a Material 3 `ColorScheme` built from explicit roles, **not** generated automatically from a seed colour (auto-generation can break contrast).

### 3.1 Light theme (default)

| Token | Hex | Role / usage | Contrast note |
|---|---|---|---|
| `background` | `#F6F7F2` | App background, warm off-white | — |
| `surface` | `#FFFFFF` | Cards, sheets, inputs | — |
| `surfaceVariant` | `#EDF2EC` | Secondary containers, skeleton base | — |
| `surfaceStrong` | `#E2EBE5` | Selected chips, subtle dividers fill | — |
| `textPrimary` | `#13221B` | Body and headings | ≥ 14:1 on background |
| `textSecondary` | `#4B5D54` | Supporting copy, captions | ≥ 7:1 on white |
| `outline` | `#B7C5BC` | Card borders, input borders | Non-text contrast ≥ 3:1 against surface |
| `primary` | `#0B6B4F` | Primary buttons, active tab, brand | White text ≥ 5:1 |
| `onPrimary` | `#FFFFFF` | Text/icons on primary | — |
| `primaryContainer` | `#C8F0DF` | Tinted success/active chips, auto mode | Dark text ≥ 7:1 |
| `onPrimaryContainer` | `#043B2B` | Text on primary container | — |
| `water` | `#1D6FA5` | Water metrics, rain/fish loop accents | White text ≥ 5:1 |
| `onWater` | `#FFFFFF` | Text/icons on water | — |
| `waterContainer` | `#D3EAF8` | Water cards, selected water chips | Use `onWaterContainer` |
| `onWaterContainer` | `#0B3857` | Text on water container | — |
| `soil` | `#8C5A2B` | Soil metrics, dry/irrigation accents | White text ≥ 6:1 |
| `onSoil` | `#FFFFFF` | Text/icons on soil | — |
| `soilContainer` | `#F4E3D2` | Soil cards, threshold band | Use `onSoilContainer` |
| `onSoilContainer` | `#4A2B12` | Text on soil container | — |
| `warning` | `#8A5A00` | Warning text/icons/borders on light surfaces | ≥ 5:1 on white |
| `warningContainer` | `#FFEBC2` | Warning banners, chips | Use `onWarningContainer` |
| `onWarningContainer` | `#4D3200` | Text on warning container | — |
| `danger` | `#B3261E` | Critical alerts, destructive actions, error text | White text ≥ 5.5:1 |
| `onDanger` | `#FFFFFF` | Text/icons on danger | — |
| `dangerContainer` | `#FFDAD6` | Critical banners, error fields | Use `onDangerContainer` |
| `onDangerContainer` | `#5F1410` | Text on danger container | — |
| `success` | `#2E7D32` | OK state icons/text | ≥ 4.5:1 on white |
| `successContainer` | `#D7F2D8` | OK chips/cards | Use `onSuccessContainer` |
| `onSuccessContainer` | `#184D1B` | Text on success container | — |
| `scrim` | `#13221B` at 48% | Modal barrier | — |
| `disabled` | `#A9B5AE` | Disabled fills | Must not be used for meaningful text |

**Warning vs danger:** warning = needs attention, not immediately destructive (sensor fault, tank temp out of band, water test out of range). Danger/critical = safety or immediate action (rain tank low blocking irrigation, sump low, E-stop engaged, expander fault). Do not use danger colour for ordinary dry soil; dry soil is soil/amber, not red.

### 3.2 Dark theme

Support system dark mode from H0 (cheap to implement with tokens) and test the core screens.

| Token | Hex |
|---|---|
| `background` | `#0E1512` |
| `surface` | `#151F1A` |
| `surfaceVariant` | `#1E2B25` |
| `surfaceStrong` | `#283A31` |
| `textPrimary` | `#E7EFEA` |
| `textSecondary` | `#A8B9AF` |
| `outline` | `#3F5349` |
| `primary` | `#6FD3AC` |
| `onPrimary` | `#003826` |
| `primaryContainer` | `#0A4D39` |
| `onPrimaryContainer` | `#C8F0DF` |
| `water` | `#7FC4F0` |
| `onWater` | `#00344F` |
| `waterContainer` | `#0D4667` |
| `onWaterContainer` | `#CDE9FA` |
| `soil` | `#E2B78C` |
| `onSoil` | `#4A2B12` |
| `soilContainer` | `#5B3A1E` |
| `onSoilContainer` | `#F6E2CE` |
| `warning` | `#F2C14E` |
| `warningContainer` | `#5E4200` |
| `onWarningContainer` | `#FFE1A6` |
| `danger` | `#FFB4AB` |
| `onDanger` | `#690005` |
| `dangerContainer` | `#8C1D18` |
| `onDangerContainer` | `#FFDAD6` |
| `success` | `#8BD88F` |
| `successContainer` | `#1D5624` |
| `onSuccessContainer` | `#D7F2D8` |

### 3.3 Data-visualization palette

- Fixed vs sensor trial arms: **Fixed-time** = soil amber `#8C5A2B` (pattern: diagonal hatch in charts, icon `schedule`); **Sensor-based** = water blue `#1D6FA5` (pattern: solid, icon `sensors`). Always include a legend with text.
- Moisture threshold band: soilContainer fill from 35–55% with labels “Water below 35%” / “Stop at 55%” (localized). Pump run markers in primary green.
- Alert severity: critical = danger; warning = warning; info = water blue/info. Include icon + label.
- Charts must remain readable in greyscale. Never rely on red/green line colour alone.

---

## 4. Typography

### 4.1 Families

| Role | Family | Fallback chain |
|---|---|---|
| Display / headings | **Manrope** (SemiBold 600, Bold 700) | Inter → Noto Sans Devanagari → Noto Sans Telugu → system |
| Body / UI / data | **Inter** (Regular 400, Medium 500, SemiBold 600, Bold 700) | Noto Sans Devanagari → Noto Sans Telugu → system |
| Devanagari glyphs | **Noto Sans Devanagari** | bundled |
| Telugu glyphs | **Noto Sans Telugu** | bundled |

Flutter implementation: set `fontFamily: 'Inter'` and `fontFamilyFallback: ['Noto Sans Devanagari', 'Noto Sans Telugu']` on the base text theme; apply Manrope for display/headline styles with the same fallback. Bundle fonts in `app/assets/fonts` (all required OFL licences included). **Never rely on device fonts for Telugu/Hindi** — missing glyphs are a release blocker.

### 4.2 Type scale

| Style | Size / line height | Weight | Family | Usage |
|---|---|---|---|---|
| `displaySmall` | 36 / 44 | 700 | Manrope | Big trial number, empty-state hero (rare) |
| `headlineMedium` | 28 / 36 | 700 | Manrope | Screen titles on scroll collapse, large KPI |
| `headlineSmall` | 24 / 32 | 700 | Manrope | Page section hero |
| `titleLarge` | 20 / 28 | 600 | Manrope | Card titles, top app bar title |
| `titleMedium` | 16 / 24 | 600 | Inter | List section titles, button emphasis |
| `bodyLarge` | 16 / 24 | 400 | Inter | Primary body copy, input text |
| `bodyMedium` | 14 / 20 | 400 | Inter | Secondary copy, list subtitles |
| `labelLarge` | 14 / 20 | 600 | Inter | Buttons, tabs, chips |
| `labelMedium` | 12 / 16 | 600 | Inter | Badges, overline labels (uppercase only in Latin) |
| `caption` | 12 / 16 | 500 | Inter | Helper text, timestamps, chart labels |
| `metricLarge` | 32 / 36 | 700 | Inter tabular | Main KPI (moisture %, temperature) |
| `metricMedium` | 24 / 28 | 600 | Inter tabular | Card metrics |
| `metricSmall` | 18 / 24 | 600 | Inter tabular | Inline metrics |

- Use tabular figures (`FontFeature.tabularFigures()`) for all live numbers to prevent jitter.
- Avoid uppercase transformation for Hindi/Telugu; uppercase only for short Latin labels.
- Text scaling: core H0 screens must remain usable at 200% system text scale. Do not set fixed-height containers around text; allow wrapping and vertical growth. Long action labels may wrap to two lines.
- Truncation: never truncate alert titles, button labels, or sensor status text. Truncate only secondary site names with ellipsis after two lines.

---

## 5. Spacing, shape, elevation, motion

### 5.1 Spacing (4 dp base)

`space.0=0`, `1=4`, `2=8`, `3=12`, `4=16`, `5=20`, `6=24`, `8=32`, `10=40`, `12=48`, `16=64`.

- Screen horizontal padding: 16 dp compact, 24 dp medium/expanded.
- Section gap: 24 dp; card internal padding: 16 dp; list row vertical padding: 12 dp.
- Bottom navigation height: 64 dp + system inset; primary bottom bars add 12 dp top padding and respect `SafeArea`.
- Minimum touch target: **48×48 dp** for primary controls; never below 44×44 dp for any tappable icon.

### 5.2 Shape

| Token | Value | Usage |
|---|---|---|
| `radius.sm` | 8 dp | Inputs, small chips, thumbnails |
| `radius.md` | 12 dp | Buttons, alert banners, list cards |
| `radius.lg` | 16 dp | Main cards, bottom sheets (top corners), dialogs |
| `radius.xl` | 24 dp | Hero loop card |
| `radius.pill` | 999 dp | Status chips, duration chips, filter chips |

### 5.3 Elevation and borders

- No heavy drop shadows. Cards: 1 dp outline (`outline` at 70% opacity) on `surface`; optional subtle shadow only on sticky bottom bars and FABs.
- Sticky primary action bar: surface + top outline + 8 dp upward blur/4% shadow.
- Modals/ sheets: standard Material 3 elevation with scrim; drag handle 36×4 dp rounded in `outline`.

### 5.4 Motion

| Token | Duration | Curve | Usage |
|---|---|---|---|
| `motion.fast` | 120 ms | ease-out | Chip selection, press feedback |
| `motion.standard` | 200 ms | cubic-bezier(0.2, 0, 0, 1) | Page transitions, banners, sheets |
| `motion.slow` | 320 ms | cubic-bezier(0.2, 0, 0, 1) | Bottom sheet expand, hero transitions |
| `motion.loopFlow` | 2400 ms | linear, repeat | Animated dots on the Home loop strip only; disabled when reduce motion is on or card is off-screen |

- Respect `MediaQuery.disableAnimations` / platform reduce-motion: replace movement with static states + cross-fades ≤120 ms.
- Never animate a countdown ring in a way that implies pump state before an ack; countdown starts only from authoritative device state.

---

## 6. Iconography

- System icons: Material Symbols Rounded (or Material Icons Round) at 24 dp default, 20 dp inline with 14–16 dp text, 28–32 dp for status heroes.
- Custom vector icons (24 dp grid, 2 dp stroke): `farm-loop` (three-node loop), `rain-tank`, `soil-probe`, `fish-tank`, `biofilter`, `grow-bed`, `sump`, `compost`, `aerator`, `return-pump`, `e-stop`.
- Icon-only buttons require a semantic label and a tooltip where hover/long-press is available. Never use an icon alone for a destructive or critical alert action.
- Do not use emoji as status icons in the UI (rendering inconsistent across Android devices).

---

## 7. Localization and script handling

### 7.1 Language behaviour

- Supported locales: `en-IN` (English), `hi-IN` (Hindi), `te-IN` (Telugu). Default: device locale if it matches one of these, otherwise English. A language switcher is available before sign-in? **No** — sign-in screen defaults by device locale; switcher is on More and in the sign-in footer as a text button.
- Apply language change immediately (rebuild app with new locale); persist in local prefs and `profiles.locale` when signed in.
- Store user-facing strings in ARB files (`app_en.arb`, `app_hi.arb`, `app_te.arb`). No hard-coded strings in widgets. Server alerts send codes + params; Flutter maps codes to ARB keys.
- Do not concatenate translated sentence fragments. Use full messages with placeholders, e.g. `zoneRunStarted(zone, seconds)`.
- Number/date formatting: `intl` with `en_IN`, `hi_IN`, `te_IN`. Units: °C, %, L, L/min, ppm, seconds. Use Indian digit grouping for INR only in commercial screens; sensor numbers use standard locale formatting. Dates: `17 Dec 2026` pattern localized; times follow locale 12/24-hour convention; relative times (“2 min ago”) localized.

### 7.2 Layout rules for Telugu and Hindi

- All buttons and chips must allow text to wrap or the row to wrap; never set `maxLines: 1` with ellipsis on primary actions.
- Avoid fixed-width buttons; use `minimumSize` and intrinsic width. Segmented controls with long words may become a vertical radio list or horizontally scrollable chips.
- Mixed-script baselines can shift; test with real Noto fonts, not fallback boxes.
- H0 launch scope: all strings on sign-in, Home, Zones, zone detail, run sheet, Water, Log test, Trial, Alerts, More, common statuses, and command/error messages. Strings outside H0 may fall back to English in `dev` builds but must be marked TODO in handoff. H1 requires 100% coverage.

### 7.3 Core glossary (agent draft — **native review required before pilot**)

| Key / English | Hindi (hi-IN) | Telugu (te-IN) |
|---|---|---|
| Home | होम | హోమ్ |
| Zones | क्षेत्र | జోన్లు |
| Water | पानी | నీరు |
| Insights | जानकारी | వివరాలు |
| More | और | మరిన్ని |
| Soil moisture | मिट्टी की नमी | నేల తేమ |
| Rain tank low | बारिश का टैंक कम है | వర్షపు ట్యాంక్ తక్కువగా ఉంది |
| Irrigation paused | सिंचाई रोकी गई है | నీటిపారుదల నిలిపివేయబడింది |
| Pump | पंप | పంపు |
| Run for 30 seconds | 30 सेकंड चलाएँ | 30 సెకన్లు నడపండి |
| Stop | रोकें | ఆపండి |
| Auto | ऑटो | ఆటో |
| Manual | मैनुअल | మాన్యువల్ |
| Estimated | अनुमानित | అంచనా |
| Log water test | पानी की जाँच दर्ज करें | నీటి పరీక్ష నమోదు చేయండి |
| Fish tank temperature | मछली टैंक का तापमान | చేపల ట్యాంక్ ఉష్ణోగ్రత |
| Trial | परीक्षण | పరీక్ష |
| Alert | चेतावनी | హెచ్చరిక |
| Offline | ऑफ़लाइन | ఆఫ్‌లైన్ |
| Retry | पुनः प्रयास करें | మళ్లీ ప్రయత్నించండి |
| Demo | डेमो | డెమో |
| Demo — simulated device | डेमो — सिम्युलेटेड डिवाइस | డెమో — సిమ్యులేటెడ్ పరికరం |
| Pump didn’t start: the rain tank is low. | पंप शुरू नहीं हुआ: बारिश का टैंक कम है। | పంపు ప్రారంభం కాలేదు: వర్షపు ట్యాంక్ తక్కువగా ఉంది. |
| You’re offline. You can view the last update, but pump controls need a connection. | आप ऑफ़लाइन हैं। आप पिछला अपडेट देख सकते हैं, लेकिन पंप नियंत्रण के लिए इंटरनेट ज़रूरी है। | మీరు ఆఫ్‌లైన్‌లో ఉన్నారు. చివరి అప్‌డేట్ చూడవచ్చు, కానీ పంపు నియంత్రణకు ఇంటర్నెట్ అవసరం. |

**Rule:** agents may use this glossary for H0; every translated string must be flagged in `docs/handoffs/i18n-review-needed.md` with locale, key, and context. Native review is an H1 exit gate.

---

## 8. Navigation and information architecture

### 8.1 Bottom navigation

Five destinations, Material 3 `NavigationBar`, labels always visible:

| Destination | Icon (outline / filled) | H0 badge |
|---|---|---|
| Home | `home` | Critical alert dot when any open critical alert |
| Zones | `grass` / custom leaf | Count of watering zones when >0 (optional) |
| Water | `water_drop` | Dot when open water test warning |
| Insights | `science` / `bar_chart` | None |
| More | `menu` / `more_horiz` | None |

Active colour `primary`; inactive `textSecondary`; labels localized. Tapping the active tab scrolls to top (not required in H0).

### 8.2 Top app bar

- Home: site name (title) + source/connection chip + notification bell with dot + overflow not needed. App bar scrolls away on Home, leaving a compact sticky header with site name + status chip.
- Detail screens: back arrow + title + optional overflow. Titles never truncate alert/zone names; allow two lines on large text.

### 8.3 Global persistent banners (in priority order, stacked max 2, others summarised)

1. **Demo ribbon** — full-width amber container: icon `science`, text “Demo — simulated device” / “Demo — seeded data”; never dismissible while demo source active.
2. **Offline banner** — `surfaceStrong`/outline: “Offline — last updated 4 min ago”; actions disabled globally with helper copy.
3. **Critical alert banner** — dangerContainer with icon, title, description, “View” action; appears at top of Home content and on other tabs as a compact top banner.
4. **Maintenance mode banner** — warningContainer: “Maintenance mode — automation paused” + “Exit” (H1).
5. **Stale data banner** — warningContainer: “Last updated 6 min ago — readings may be out of date” when online expected but state is old.

---

## 9. Component library

Each component must exist as a reusable widget with light/dark, text-scale, loading, disabled, and error variants where applicable. Components live in `app/lib/core/widgets`; feature variants stay in feature folders.

| Component | Anatomy | States / rules |
|---|---|---|
| **LoopStrip** | Three connected nodes: Water → Fish-to-crops → Waste-to-soil, each with icon, short label, status dot; small flow dots animate only when motion allowed | Statuses: OK (success), attention (warning), blocked/low (danger), unknown (neutral). Tappable nodes deep-link to Water/Zones/Trial help. H0 can be static summary with statuses. |
| **StatusChip** | 24 dp tall pill: 14 dp icon + label | Variants: ok, warning, critical, info, neutral, estimated (dashed outline + calculator icon), demo. Always icon + text. |
| **AlertBanner** | Leading icon, title, one-line guidance, optional action | Critical: dangerContainer; warning: warningContainer; info: waterContainer. Tapping opens detail. Never dismissible without resolve/ack unless informational. |
| **ZoneCard** | Top row: zone name + StatusChip; middle: moisture metric + unit + threshold bar; bottom: pump state + today runtime + chevron | Tap → zone detail. Shows “Blocked — rain tank low” instead of “Dry” when blocked. Skeleton while loading; error row if invalid. |
| **ThresholdBar** | Horizontal track 0–100% with shaded band between on/off thresholds; marker for current moisture; labels at ends | 12 dp height rounded; current marker is a 4 dp vertical pill with a 12 dp dot; accessible semantics: “Soil moisture 42 percent. Water below 35, stop at 55.” |
| **MetricTile** | Label, value (tabular), unit, optional status chip, optional helper text | Used in water/trial summaries. Value never wraps mid-number; unit may wrap below. |
| **ActuatorControl** | Button/sheet trigger with icon + label; disabled reason helper below | Disabled state has visible reason text, not just faded colour. For running state, becomes a Stop button. |
| **RunSheet** | Bottom sheet: title, sensor context, duration chips (10/30/60 s), safety note, primary “Start watering” button, cancel | Confirm button disabled offline/blocked; shows block reason in a danger callout; on confirm, sheet closes and button transitions to Sending. |
| **CountdownBar** | Linear progress bar + “Running — 18 s left” + Stop button | Runs only from authoritative device state; Stop always enabled while running; if state stale while “running”, switch to warning “Waiting for device…”. |
| **ModeSelector** | Segmented control Auto / Manual with icons | Changing requires ConfirmSheet explaining effects; current mode highlighted; disabled offline. |
| **ConfirmSheet** | Title, consequence text, primary confirm (danger variant for destructive), cancel | Required for mode change, maintenance actions, aerator/return pauses (H1). |
| **WaterTestField** | Label, unit suffix, numeric input, helper range, inline error | Decimal keyboard; accepts comma/dot; validation localized; range hint always visible. |
| **TestResultRow** | Parameter, value + unit, status icon/chip, measured range | Out-of-range uses warning colour + icon + “Above your range” text. |
| **TrialComparison** | Two labelled cards (Fixed-time, Sensor-based), runtime, estimated litres, delta, method note, small bar chart | Always shows “Estimated” chip and method note; uses solid/hatch patterns; no “winner” language unless trial completed and statistically honest copy. |
| **SafetyNoteCard** | Water container with icon + title + short body | Used for rainwater/fish note, model fish note, estimated-water note. Not dismissible. |
| **LanguageTile** | Radio list of English / हिन्दी / తెలుగు with native names and check icon | Selection applies immediately; current language check; works offline. |
| **EmptyState** | 96–120 dp illustration, title, one sentence, primary action | No dead ends. |
| **ErrorState** | Icon, title, localized explanation, support code, Retry/Back | Inline for cards; full-screen only when no cached data exists. |
| **Skeleton** | Rounded blocks on `surfaceVariant` with subtle shimmer disabled under reduce motion | Shown only on first ever load; cached content renders immediately instead. |
| **Snackbar** | Single-line message + optional action | Used for non-critical confirmations (“Test saved”). Critical errors use banners/dialogs, not snackbars alone. |

---

## 10. Screen specifications

### 10.1 Screen inventory

| # | Screen | Horizon | Purpose | Key actions |
|---|---|---|---|---|
| S-01 | Sign in | H0 | Authenticate seeded/local account | Sign in, language switcher |
| S-02 | Home / Dashboard | H0 | See status, alerts, loops, quick actions | View alert, run water, log test, open tabs |
| S-03 | Zones list | H0 | Compare four zones at a glance | Open zone |
| S-04 | Zone detail | H0 | Deep view + manual control | Run, Stop, view IR, thresholds |
| S-05 | Run sheet | H0 | Choose duration + confirm | Start watering |
| S-06 | Water | H0 | Aquaponics/rain/sump/E-stop + water tests | Log test, open test, help |
| S-07 | Log water test | H0 | Capture pH, ammonia, nitrite, temp, notes | Save test |
| S-08 | Water test detail | H0 | See values, ranges, status | Back, (H1 edit/delete) |
| S-09 | Insights / Trial list | H0 (one seeded trial) | Show trial summary | Open trial |
| S-10 | Trial detail | H0 | Compare arms, live today, limitations | Back, (H1 add observation/export) |
| S-11 | Alerts list | H0 | Triage alerts | Filter, open, ack |
| S-12 | Alert detail | H0 | Understand + act | Acknowledge, deep-link action |
| S-13 | More | H0 | Device info, read-only automations, language, help, sign out | Navigate |
| S-14 | Device info | H0 | Firmware/config/last seen/signal | Back |
| S-15 | Automations (read-only) | H0 | Show thresholds/limits | Back |
| S-16 | Language | H0 | Switch language | Select |
| S-17 | Help & safety | H0 | Rainwater/fish/estimated notes, emergency guidance | Back |
| S-18 | Sign out confirmation | H0 | Confirm sign out / clear cache | Sign out, cancel |
| S-19 | Device provisioning | H1 | QR + BLE Wi-Fi setup | Scan, connect, save |
| S-20 | Maintenance | H1 | Bounded pauses, checklists | Pause/resume, logs |
| S-21 | Config editor | H1 | Edit rules with validation | Save, preview, apply |
| S-22 | Trial wizard/observations | H1 | Create/manage trial | Start, add observation |
| S-23 | Fleet / Org | H2 | Multi-site management | Filter, open site |
| S-24 | Reports / Billing | H2 | Export, subscriptions | Export, manage plan |

### 10.2 S-01 Sign in [H0]

- Layout: centred loop mark, “Farm Loop” wordmark, one-line localized promise, email field, password field with show/hide, primary “Sign in” button, inline error area, language text button at footer (“English · हिन्दी · తెలుగు”), small version text.
- No sign-up link in H0. No social buttons in H0.
- Loading: button shows inline spinner and disables fields; errors map `Invalid login credentials` to localized “Email or password is incorrect.” Network errors show “Could not reach Farm Loop. Check your connection and try again.”
- Demo hint is **not** shown on the sign-in screen in production builds; H0 demo builds may show a subtle “Demo build” footer, never credentials.

```text
┌──────────────────────────────────┐
│                                  │
│            ◯ Farm Loop           │
│   See your water. Grow with less.│
│                                  │
│   Email                          │
│   [ farmer@example.com         ] │
│   Password                       │
│   [ ••••••••••••          👁 ] │
│   [        Sign in             ] │
│                                  │
│   English · हिन्दी · తెలుగు        │
│   v0.1.0 (H0)                    │
└──────────────────────────────────┘
```

### 10.3 S-02 Home / Dashboard [H0]

**Job:** in three seconds, tell the farmer whether anything is wrong, what to do, and that the farm is alive.

**Structure (top to bottom):**

1. Compact header: site name, source chip (Live / Demo / Offline), bell with alert dot.
2. Persistent banners: Demo ribbon (if applicable), Offline/Stale banner, critical alert banner.
3. **Farm Loop card** (hero, radius.xl): LoopStrip with three loop nodes and short status labels. Tapping a node opens Zones, Water, or the Waste-to-soil help section.
4. **Alerts summary row** (if no critical banner): “2 warnings” chip or “All clear” state; opens Alerts.
5. **Water today card**: estimated litres used today (from runtime × flow), total pump time today, method label “Estimated”; if flow not calibrated show “Not calibrated”.
6. **Zones preview**: horizontal or 2×2 list of zone tiles with moisture %, status chip, pump icon if running; “See all zones”.
7. **Quick actions**: “Water a zone” (opens Zones), “Log water test”, “View trial”.
8. **Last updated** caption + source line.

**States:**

| State | Behaviour |
|---|---|
| First load, no cache | Skeleton blocks for header/cards/loop; no full-screen spinner |
| Cached + online | Cached content immediately; fresh data swaps in; subtle refresh indicator not blocking |
| Offline | Offline banner; all quick actions that lead to actuation open with controls disabled and reason; read-only views still open |
| Low rain water | Critical banner directly under header; Loop card Water node shows “Tank low”; Zones quick action still opens list but run buttons disabled |
| Demo/simulator | Demo ribbon above all content; loop card normal; water/trial labels carry “Estimated” and “Demo” where seeded |
| Sensor invalid | Zone tile shows “Sensor unavailable” with neutral/warning icon; no fake % |

```text
┌────────────────────────────────────┐
│ Farm Loop Model Farm     [Demo] 🔔 │
│ Auto · Last updated 2 s ago        │
├────────────────────────────────────┤
│ ⚠ RAIN TANK LOW                    │
│ Irrigation is paused to protect    │
│ the pump. Refill the rain tank.    │
│ [ View alert ]                     │
├────────────────────────────────────┤
│ YOUR FARM LOOP                     │
│  💧 Water → 🐟 Fish → ♻ Waste     │
│  Tank low    25.1 °C    Compost    │
├────────────────────────────────────┤
│ WATER USED TODAY        Estimated  │
│ 4.2 L       Pump time 1 min 48 s   │
├────────────────────────────────────┤
│ ZONES                     See all → │
│ Zone 1  38%   [Blocked]            │
│ Zone 2  46%   [OK]                 │
│ Zone 3  31%   [Dry]                │
│ Zone 4  —     [Sensor unavailable] │
├────────────────────────────────────┤
│ QUICK ACTIONS                      │
│ [ Water a zone ] [ Log water test ]│
│ [ View trial ]                     │
└────────────────────────────────────┘
 Home   Zones   Water   Insights  More
```

**Copy rules:** the critical banner says what happened, what the system did, and what the farmer should do. It does not say “Error 2F”.

### 10.4 S-03 Zones list [H0]

- Header title “Zones”; short helper: “Soil moisture is a relative index from each probe’s dry/wet calibration.”
- Four `ZoneCard`s in order 1–4, each with threshold bar and block reason when applicable. If rain tank low, a persistent inline callout at top: “Irrigation paused — rain tank is low.”
- Pull-to-refresh allowed but not required; no empty state in H0.

### 10.5 S-04 Zone detail [H0]

**Structure:** zone title + status chip; large moisture metric (`metricLarge`, %) + ThresholdBar with labelled band; sensor raw/valid line in secondary text; pump card (state, countdown bar if running, today’s runtime, estimated litres today, Stop button when running, “Water now” button otherwise); soil calibration summary (read-only dry/wet values in H0); IR activity row (“No motion detected” / “Motion detected 2 min ago — informational only”); rule summary (Auto: water below 35%, stop at 55%, max 8 s, cooldown 5 min, daily limit 6 min); safety note if blocked (“Blocked: rain tank is low”).

**Run button rules:** enabled only if online, device online, mode AUTO or MANUAL (manual runs allowed in both), no active run on this zone, no block (`LOW_RAIN_WATER`, `E_STOP_ENGAGED`, `SENSOR_INVALID`? — sensor invalid does **not** block manual run on a working pump unless policy says; see doc 03. For H0, block manual run on `LOW_RAIN_WATER`, `SUMP_LOW`, `E_STOP_ENGAGED`, `EXPANDER_FAULT`, `DEVICE_OFFLINE`; sensor invalid shows warning but manual run is allowed because a farmer may need to water by eye. State this in UI helper.) A disabled button always shows the reason directly beneath it.

### 10.6 S-05 Run sheet [H0]

- Opens as a bottom sheet (radius.lg top corners, scrim). Title “Water Zone 1”. Context line: “Soil moisture 38% · Auto threshold: water below 35%”.
- Duration chips: 10 s, 30 s, 60 s; 30 s preselected. Helper: “Pump stops automatically when the time ends. Maximum manual run is 60 seconds.”
- Safety callout when relevant (e.g., “Rain tank is low — watering is disabled.”).
- Primary button: “Start watering for 30 s” (updates with chip); disabled if blocked/offline. Secondary text button “Cancel”.
- On confirm: send command once; sheet closes with haptic (if enabled); Zone card + Home show “Sending…” then authoritative “Running — 29 s left” and Stop.
- Double-tap prevention: button disabled after first tap; per-zone `commandInFlight` guard; idempotency key stable per command.

### 10.7 S-06 Water [H0]

**Structure (top to bottom):**

1. Header “Water”, badge “Model fish” (or “Live stock” later, warning-coloured).
2. SafetyNoteCard: “Rainwater is not fish-ready. Test it before any use with fish. This app will not top up the fish tank automatically.”
3. **Water sources & fish loop card**: rain tank status (OK / Low), fish tank temperature + configured band (e.g., “25.1 °C · within 22–30 °C”) with “Indicative for model fish — set range for your species” helper, sump status, E-stop status, return pump state, aerator state (On / Paused for maintenance). Each row icon + label + status chip. H0 displays read-only states; controls for maintenance are H1.
4. **Water quality** section: latest test summary (date, pH, ammonia, nitrite, status), “Log water test” primary action, list of recent tests (last 5 with “See all” H1). If no tests: empty state “No water tests yet — log your first test.”
5. **What to do** guidance card for out-of-range latest result, if any, with “Guidance only — follow your local extension or test-kit instructions.”

### 10.8 S-07 Log water test [H0]

- Fields: Date & time (defaults now; limited to last 7 days and not future), pH (0–14, step 0.1), Ammonia (0–8 ppm, step 0.01/0.05), Nitrite (0–5 ppm, step 0.01/0.05), Temperature °C optional (0–45), Notes optional (max 500 chars).
- Each field shows the site’s target range as helper text. Live inline validation; out-of-range values are allowed (that is the point) but the form shows a warning preview: “This will be flagged as above your range.”
- Save button disabled offline in H0 with helper: “Connect to the internet to save a water test.” H1 adds offline outbox.
- On save success: pop back to Water, snackbar “Water test saved”, list refreshes via cache update. Duplicate submit blocked.

### 10.9 S-09/S-10 Trial [H0]

**Trial list (Insights):** title “Water trial”, one seeded trial card: name, crop, dates, status “Running”, two arm chips, “7 days + today” context. In H0 there is no “New trial” button; show a disabled/H1 note only if space allows (better: omit until H1).

**Trial detail:**

1. Trial header: name, crop, site, date range, “Demo — seeded history” chip if seeded.
2. Two `TrialComparison` cards side by side on ≥ 400 dp width, stacked below:
   - Fixed-time arm: zone name, schedule summary (e.g., “15 s every 2 h, 06:00–18:00”), flow L/min, total runtime, estimated litres.
   - Sensor-based arm: zone name, thresholds (“35% / 55%”), flow L/min, total runtime, estimated litres.
3. Today's live runtime bars (Fixed vs Sensor) sourced from daily counters; if today is seeded/simulated, label it.
4. Delta line: “Sensor arm used 0.8 L less so far (Estimated)” — only if flow rates are valid; otherwise “Add flow calibration to compare litres.”
5. Method note (always visible): “Estimated water = pump run time × measured flow rate (L/min). This short trial compares two small beds; it does not prove yield differences.”
6. Limitations card: small sample, one site, weather variation, runtime-based estimate, not yield advice.
7. H1 placeholders (not in H0): observations timeline, add observation, export.

### 10.10 S-11/S-12 Alerts [H0]

- **Alerts list:** filter chips All / Open / Critical / Warning / Resolved (local filtering, cheap). Each row: severity icon, title, site/zone context, relative time, status chip (Open / Acknowledged / Resolved). Resolved rows dimmed but readable. Empty state: “No alerts — your farm is steady.”
- **Alert detail:** large severity icon + title, opened time, current status, what happened, what the system did, what to do, context values (e.g., rain tank sensor state, irrigation blocked). Primary action varies by code:
  - `LOW_RAIN_WATER`: text guidance “Refill the rain tank. Irrigation resumes when the float reads OK for 5 seconds.” Action: “Acknowledge” (operator/owner). No “Ignore”.
  - `WATER_PH_OUT_OF_RANGE` etc.: “View water test”; “Acknowledge”.
  - `DEVICE_OFFLINE`: “Check power and Wi-Fi”; “Acknowledge”.
  - Generic: “Acknowledge” if open and role permits.
- Acknowledge does **not** resolve; resolution only comes from device/back-end condition clearing. After ack, show “Acknowledged by you · waiting for condition to clear” for device alerts.
- A resolved alert's detail shows resolved time and who acknowledged (if any).

### 10.11 S-13 to S-18 More [H0]

- **More list:** profile name/email + role chip; Device info; Automations (read-only); Language; Help & safety; Sign out. Demo footer: app version, environment, build hash.
- **Device info:** device name/ID, hardware rev, firmware version, config version, applied config hash, last seen relative + absolute, online status, Wi-Fi signal (if present), source (live/simulator). No secret, SSID, or IP shown in H0.
- **Automations (read-only):** cards for Irrigation, Mist, Aquaponics, Sampling; values and plain-language explanation; note “Editing is coming in the pilot release. The device is running these rules locally.”
- **Language:** native names English / हिन्दी / తెలుగు with radio selection; applies immediately; helper “More languages coming later.”
- **Help & safety:** sections for rain water not fish-ready, model fish vs live fish, estimated water method, E-stop and power-loss behaviour, what happens offline; contact placeholder omitted in H0.
- **Sign out:** confirmation sheet; clears local cache and realtime subscriptions; returns to Sign in.

---

## 11. Key flows

### 11.1 Manual watering flow

```mermaid
sequenceDiagram
    actor F as Farmer
    participant A as Flutter app
    participant DB as Supabase RPC/DB
    participant W as Worker
    participant D as Device or simulator
    F->>A: Tap "Water now" on Zone 1
    A->>A: Check online + block flags; open RunSheet
    F->>A: Choose 30 s + Start watering
    A->>DB: request_command(run_actuator, irrigation.zone.1, 30s, idem key)
    DB-->>A: command row pending
    A->>A: Show Sending…, disable repeat
    DB-->>W: pending command (poll/notify)
    W->>D: MQTT cmd (expires_at = now + 30s)
    D-->>W: ack accepted
    W->>DB: status accepted
    D-->>W: state snapshot on=true, remaining_s
    DB-->>A: Realtime state + command update
    A->>A: Show Running — countdown from state; Stop visible
    D-->>W: ack completed + state off
    W->>DB: status completed, actuator_events, actuator_daily
    DB-->>A: Realtime update
    A->>A: Show Completed + updated runtime/litres
```

### 11.2 Low-water interlock flow

```mermaid
flowchart TD
    A[Rain float opens / wire breaks] --> B[ESP32 debounces 3 s]
    B --> C[LOW_RAIN_WATER active]
    C --> D[Stop all irrigation pumps within 1 control cycle]
    C --> E[Reject new irrigation commands with LOW_RAIN_WATER]
    C --> F[Publish event alarm.raised + state]
    F --> G[Worker upserts alert + resolves on alarm.cleared]
    G --> H[App shows critical banner + disables irrigation]
    H --> I[Farmer refills tank]
    I --> J[Float reads OK for 5 s]
    J --> K[Event alarm.cleared; irrigation unblocks]
```

### 11.3 Water test + trial update flow

1. Farmer logs test → RPC validates and inserts → out-of-range alerts created in the same transaction → Water screen updates from realtime/cache.
2. Device/simulator runs pump → state `today_runtime_s` updates → worker upserts `actuator_daily` → trial summary RPC reflects new runtime → app refreshes trial card if visible.
3. No photos, exports, or trial creation in H0.

### 11.4 Language switch flow

More → Language → tap हिन्दी → locale provider updates → `MaterialApp.locale` changes → all mounted screens rebuild with `app_hi.arb`; choice stored locally and (H1) in profile.

---

## 12. Data-visualization rules

- **One number per card.** Do not crowd a card with six metrics. Zone cards show moisture + state; detail shows runtime and litres.
- **Units always visible** next to the number (`38%`, `25.1 °C`, `4.2 L`). Use non-breaking space between number and unit.
- **Thresholds are shown, not implied.** ThresholdBar labels and the rule summary make automation explainable.
- **No fake precision.** Soil moisture is integer %; tank temp one decimal; litres one decimal; runtime as `1 min 48 s` below 1 hour, `1 h 12 min` above. Estimated litres use one decimal.
- **Comparison charts:** show both arms with direct labels, not a legend far away; include zero baseline for bar charts; label the estimated nature.
- **Missing data:** show a gap/“No data”, never interpolate and present as real. Charts in H1 must mark gaps.
- **Live values:** update without layout shift; tabular figures; animate only a subtle value cross-fade if motion allowed.

---

## 13. Accessibility

Target WCAG 2.2 AA for core H0 screens.

| Area | Requirement |
|---|---|
| Colour contrast | Text ≥ 4.5:1; large text ≥ 3:1; UI components/borders ≥ 3:1 against adjacent colours. Verify with automated contrast checks and manual review. |
| Colour independence | Status chips have icon + text; charts have labels/hatching; moisture is not conveyed by red/green alone. |
| Touch targets | 48×48 dp primary; 44×44 dp absolute minimum; spacing ≥ 8 dp between adjacent targets. |
| Screen reader | Every icon-only button has a semantic label; `StatusChip` announces “Critical: Rain tank low” style semantics; charts have summary semantics or accessible table alternative (H1). |
| Focus order | Visual order = reading order; bottom sheets trap focus and restore on close. |
| Text scaling | 200% system font on sign-in, Home, Zone detail, Run sheet, Water, Log test, Trial, Alerts: all primary actions reachable; no clipped text. |
| Reduce motion | Loop-flow animation and shimmer stop; transitions become short cross-fades. |
| Haptics | Optional subtle haptic on start/stop confirm; never the only feedback. |
| Forms | Visible labels (not placeholder-only), helper text, inline errors tied to fields, error summary announced. |
| Timeouts | No session timeout while actively used; countdowns announced at start/stop, not every second. |
| Emergency information | Help & safety content readable at 200% zoom and available offline (cached static content). |

---

## 14. Content design and microcopy

### 14.1 Voice

- Short, concrete, active sentences. Address the farmer as “you”. No jargon unless explained once: “Relative soil moisture” is explained as “0% = dry calibration, 100% = wet calibration”. “Estimated” always paired with why.
- Never blame the user. Errors say what happened, what the system did, and what to do next.
- Alert titles in sentence case (Latin); no exclamation marks; no anthropomorphism (“The farm is thirsty!” is banned).
- Numbers: use local formatting; avoid ambiguous dates like 03/04.

### 14.2 Message patterns

| Context | Pattern | English example |
|---|---|---|
| Critical device alert | What happened + what the system did + next action | “Rain tank is low. Irrigation is paused to protect the pump. Refill the rain tank.” |
| Warning | What is off + range + next step | “Fish tank is 31.2 °C — above your 22–30 °C range. Check aeration and shade; confirm the safe range for your fish.” |
| Blocked action | “{Action} unavailable” + reason | “Watering unavailable — rain tank is low.” |
| Command rejected | “Pump didn’t start: {reason}.” | “Pump didn’t start: the rain tank is low.” |
| Offline | What still works + what needs connection | “You’re offline. You can view the last update, but pump controls need a connection.” |
| Stale | Age + uncertainty | “Last updated 6 min ago — readings may be out of date.” |
| Demo | What is simulated | “Demo — simulated device. No physical pump is controlled.” |
| Estimated | Value + method | “Estimated water = pump run time × measured flow rate.” |
| Empty | No blame + next action | “No water tests yet. Log your first test to start a record.” |
| Success | Brief confirmation | “Water test saved.” |

### 14.3 Error-code copy map (H0)

| Code | English title | Guidance |
|---|---|---|
| `LOW_RAIN_WATER` | Rain tank is low | Irrigation is paused to protect the pump. Refill the rain tank. |
| `SUMP_LOW` | Sump is low | The return pump is paused to protect it. Check the aquaponics sump water level. |
| `E_STOP_ENGAGED` | Emergency stop is engaged | Pumps and mist maker are stopped. Aerator remains on. Release the stop and check the system before restarting. |
| `DEVICE_OFFLINE` | Device is offline | Check power and Wi-Fi at the control box. Live controls are unavailable until it reconnects. |
| `SOIL_SENSOR_FAULT` | Soil sensor unavailable | Zone {n} moisture reading is invalid. Automatic watering for this zone is paused. |
| `DHT_FAULT` | Air sensor unavailable | Mist automation is paused because air temperature and humidity cannot be read. |
| `TANK_TEMP_HIGH` | Fish tank is too warm | Tank is {value} °C — above your {max} °C range. Check shade and aeration. |
| `TANK_TEMP_LOW` | Fish tank is too cool | Tank is {value} °C — below your {min} °C range. Check the range for your fish. |
| `IO_EXPANDER_FAULT` | Control expander fault | Return-pump control is unavailable. Aerator remains fail-safe on. Check the control box wiring. |
| `CLOCK_UNSYNCED` | Time not synchronised | Scheduled watering is paused until the controller gets the time. |
| `WATER_PH_OUT_OF_RANGE` | pH outside your range | Measured {value} — your range is {min}–{max}. Check with your test kit and local guidance. |
| `WATER_AMMONIA_OUT_OF_RANGE` | Ammonia outside your range | Measured {value} ppm — your limit is {max} ppm. Follow local extension guidance before adding fish. |
| `WATER_NITRITE_OUT_OF_RANGE` | Nitrite outside your range | Measured {value} ppm — your limit is {max} ppm. Follow local extension guidance before adding fish. |
| `COMMAND_EXPIRED` | Command expired | The device did not receive the request in time. Check the connection and try again. |
| `DURATION_EXCEEDS_LIMIT` | Too long for manual run | Manual watering is limited to {max} seconds. |

Full alert catalog is in doc 05 §11. Hindi/Telugu versions of these keys are required in H0 for the codes surfaced by H0.

### 14.4 Forbidden copy

- “AI-powered”, “smart” as a substitute for an explanation, “100% water savings”, “guaranteed yield”.
- “Just”, “simply”, “obviously” in instructions.
- Technical raw error strings, HTTP codes, stack traces, device MAC/IP, SSID, or internal IDs in primary UI.
- “Fish-safe rainwater” or any implication that unfiltered/unmanaged rainwater can be added directly to a fish tank.

---

## 15. Responsive and tablet behaviour

- **Compact (< 600 dp):** one-column; bottom navigation; cards full width; trial cards stacked.
- **Medium (600–839 dp):** max content width 720 dp centred; dashboard Water + Zones side by side; trial cards side by side; bottom nav may become navigation rail if implemented (optional H1).
- **Expanded (≥ 840 dp):** navigation rail; two-column detail layouts; max content width 960 dp. Not required for H0; ensure no stretched full-width cards on tablets in H1.
- Landscape: core H0 flows must not crash; Run sheet and Log test must remain scrollable and keyboard-visible.

---

## 16. Design handoff and QA checklist

### 16.1 Source of truth

- This document + `design/tokens.json` are authoritative for H0. No Figma file is required for H0; if a designer creates one later, pages should be: `00 Cover & principles`, `01 Foundations` (colour, type, spacing, icons), `02 Components`, `03 H0 flows`, `04 H1 flows`, `05 H2 fleet`, `06 Localization`, `07 Motion`.
- Token JSON keys map to Dart constants generated by a small script or copied into `app/lib/app/theme/tokens.dart`. Do not scatter hex codes through widgets.
- Icons not available in Material Symbols should be added as SVG assets in `app/assets/icons` with `currentColor` tinting and semantic labels.

### 16.2 Design QA checklist (every H0 screen)

- [ ] Light and dark themes use tokens; no hard-coded colours except transparent overlays.
- [ ] 360×800 dp screenshot in English, Hindi, Telugu: no clipped primary action, no overlapping text, no tofu boxes.
- [ ] Text scale 200% on core screens: primary actions reachable, no overflow errors.
- [ ] Every status has icon + text, not colour alone.
- [ ] Every disabled control explains why.
- [ ] Stale/offline/demo/estimated states are visibly distinct and truthful.
- [ ] Screen reader labels exist on icons, status chips, and charts.
- [ ] Tap targets measured ≥ 48 dp (absolute minimum 44 dp).
- [ ] No hard-coded user-facing strings; all keys exist in en/hi/te for H0 scope.
- [ ] Loading, empty, error, and success states implemented (not only the happy path).
- [ ] Sign-out clears cached data and returns to Sign in.
- [ ] Demo ribbon persists across every tab when the site is demo.

### 16.3 H0 visual acceptance snapshots

Capture and store in `docs/handoffs/screenshots/`:

1. Sign in — English.
2. Home — default healthy state, English/Hindi/Telugu.
3. Home — low rain water critical state, English/Telugu.
4. Zone detail + Run sheet — English.
5. Run sheet blocked (low water) — English.
6. Water screen + Log test with out-of-range preview — English/Hindi.
7. Trial detail — English/Telugu.
8. Alerts list + low-water alert detail — English.
9. Offline state on Home — English.
10. More → Language — Hindi/Telugu selected.
