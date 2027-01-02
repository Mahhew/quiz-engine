# Investor Demo Script — Quiz Engine (dry-run)

| | |
|---|---|
| **Purpose** | One-pager + click-through checklist for tomorrow's investor meeting (SHIP-IT window). Demo polish only — no new features in the build. |
| **Owner** | Architect |
| **Product** | Quiz Engine — local-first quiz/testing software (Python; FastAPI + htmx web tier; WCAG 2.1 AA). |
| **Demo asset** | Shipped sample: **"Sample Science Quiz"** (`examples/sample_quiz.json`) — 8 questions, all 8 types, sections Basics/Core/Advanced, pass threshold 0.6. |

---

## 1. Problem (the "why") — ~30 sec

Most quiz tooling sits at one of two extremes: **heavyweight cloud LMSs** (cost, accounts, vendor lock-in, requires internet) or **bare-bones quiz apps** (single question type, no real scoring, no history). The gap: a **local-first, portable, comprehensive** testing tool that works offline, scores richly, and is accessible by default — with **no cloud, no database, no lock-in**.

## 2. What it is (feature tour) — mapped to the real product

- **Local-first engine** — quizzes are plain JSON on disk; a single `quiz serve` process; **no cloud, no DB, works offline**. Backup = copy the folder.
- **8 question types** — single-select, multi-select, true/false, fill-in-the-blank, short answer, matching, ordering, numeric.
- **JSON import** — versioned schema (1.x, additive), validated on load, with image references.
- **Resumable sessions** — state saved after every step; **refresh or restart resumes exactly** (same order, progress, timing budget).
- **Weighted scoring + breakdowns** — `points × weight` per question; totals by **category, section, and overall**; pass/fail vs threshold.
- **Web frontend** — `quiz serve`, server-rendered (FastAPI + htmx), **WCAG 2.1 AA**, four screens: home / runner / review / history.
- **History + export** — attempt history; export any attempt as **JSON or CSV**.

## 3. Live demo flow (click-through)

> Run from a clean state. Each step = one beat; say the line, then click.

1. **Launch** — `quiz serve` (systemd service `quiz-engine`, `127.0.0.1:8000`). Open the app.
2. **Home** — show the quiz list; point at the **Sample Science Quiz** card. Click **Start**.
3. **Q1 · single-select** — "What planet is known as the Red Planet?" → choose **Mars** (radio group). *Beat: orientation header shows "Question 1 of 8" + progress.*
4. **Q2 · multi-select** — "Select ALL base SI units" → check **metre, second, kilogram** (not newton). *Beat: partial-credit + weighting (×1.5) under the hood.*
5. **Q3 · true/false** — "Sound travels faster in water than in air" → **True**.
6. **Q4 · fill-in-the-blank** — H₂O formula → two blanks (**Water**, **dihydrogen monoxide**); note the **image** renders with alt text.
7. **Q5 · short answer** — "gas plants absorb for photosynthesis" → **carbon dioxide** (or CO2). *Beat: tap **Show hint** — scaffolding without spoiling.*
8. **Q6 · matching** — element → symbol (**Na / Fe / Au**); distractors (Ag, Gd) visible. *Beat: keyboard-friendly selects.*
9. **Q7 · ordering** — smallest→largest: **cell → tissue → organ → organ system** (move up/down). *Beat: accessibility — fully keyboard operable.*
10. **Q8 · numeric** — boiling point of water → **100** (±0.5 accepted).
11. **Resume beat (optional, strong)** — mid-quiz, **refresh the browser**: the session resumes exactly where it left off. *This is the "resumable sessions" proof point.*
12. **Finish → Review** — show **score breakdown**: total + by **category** (astronomy/physics/chemistry/biology) + by **section** (Basics/Core/Advanced); per-question given-vs-expected with **explanation**.
13. **Export** — export the attempt as **JSON** (and mention **CSV**). *Beat: portable, offline, no lock-in.*
14. **History** — show the attempt in **history**; tie back to "track progress over time."

## 4. Closing talking points (roadmap)

- **Question bank** — reusable questions with global IDs; compose quizzes from a bank, no duplication.
- **Adaptive difficulty** — next question chosen from running performance; personalized pacing.
- **Item analysis** — per-question difficulty, discrimination, distractor analysis from accumulated attempts; evidence-based quiz improvement.
- **Through-line:** every step stays **local-first, accessible, and lock-in-free** — the same principles that make v1 clean make the roadmap additive.

---

## Dry-run checklist (prep + fallback)

- [ ] `quiz serve` running (systemd `quiz-engine`, `127.0.0.1:8000`); `GET /healthz` returns 200.
- [ ] Browser at the **home** screen with the Sample Science Quiz card visible; **no stale open sessions** cluttering the list (clear `examples/sessions/` if needed).
- [ ] Click through **all 8 question types once** before the meeting; confirm each renders + submits.
- [ ] Confirm **review** shows category + section breakdowns and per-question explanations.
- [ ] Confirm **export** produces JSON (and CSV) without error.
- [ ] Practice the **refresh/resume** beat once (mid-quiz refresh → resumes at same question).
- [ ] **Keyboard-only** pass once (no mouse) — accessibility proof point.
- [ ] Fallback: if the service is down, `quiz serve` manually from the repo; if the port is busy, `QUIZ_PORT` override.
- [ ] Keep the demo to the 14 beats above — **no new features** during the ship window.