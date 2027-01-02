# Pre-Investor Polish Verification Plan — Theme & Comfort + Right/Wrong Coloring

**Status:** PLAN — awaiting the Engineer's branch/PR (theme-selector fix + right/wrong coloring). Execute on landing.
**Context:** Quiz Engine v0.3.0 shipped; live demo `http://127.0.0.1:8000`. The user tested the live demo and flagged: (1) theme selectors, (2) right/wrong coloring. The Engineer is fixing both. This plan targets the post-fix state.
**Charter:** every defect → local `qa/bugs/BUG-0NN-*.md` record **and** a GitHub issue (`gh issue create`) with a severity label (blocker/major/minor/trivial). Only **blocker/major** block shipping; minor/trivial go to the post-meeting backlog. Sign-off is advisory (PM makes the final done call).

---

## Scope

### A. Theme & comfort (UI-10)
The theme/comfort selectors must **apply visually** and **persist across reloads** (cookie-backed + server-rendered). Full chain to verify:
`<select>` control → `POST /prefs` → `quiz_prefs` cookie (`"theme|textsize|motion"`) → server-rendered `<html data-theme data-textsize data-motion>` → CSS applies.

- **Theme:** light / dark.
- **Text size:** sm / md / lg.
- **Motion:** normal / reduce (reduced motion).

User-flagged focus: **light mode** AND **text-size** selectors. Regression guard: **dark mode** + **reduced motion** must still work.

### B. Right/wrong coloring
Color must be present in **both**:
- practice-mode instant feedback (`.feedback-panel` → `.feedback-verdict` / `.verdict-correct` / `.verdict-incorrect`), and
- review-screen verdicts (`.verdict-correct` / `.verdict-incorrect` in `review_body.html` / `review_region.html`).

Accessibility preserved: verdicts are **NOT color-only** (✓/✗ icon + word retained); color contrast meets **WCAG 2.1 AA**.

---

## Current baseline (pre-fix, for reference)
- `base.html`: `<html lang="en" data-theme="{{ prefs.theme }}" data-textsize="{{ prefs.textsize }}" data-motion="{{ prefs.motion }}">`; prefs form (theme/textsize/motion `<select>`) → `POST /prefs`; first-visit JS follows OS `prefers-color-scheme` when no cookie.
- Cookie `quiz_prefs` = `"theme|textsize|motion"`; `_parse_prefs()` + `/prefs` route merge submitted prefs into the cookie.
- `styles.css`: `:root` light vars (`--text #1a1a2e`, `--accent #1d4ed8`, `--card #ffffff`, `--bg #f4f4f8`); `html[data-theme="dark"]` dark vars (`--text #e8e8f0`, `--accent #8ab4f8`, `--card #23233a`, `--bg #16161e`); `html[data-textsize="sm|md|lg"]` → font-size 90% / 100% / 112%; `html[data-motion="reduce"]` motion dampening.
- `feedback_panel.html` + `review_body.html`: `.verdict-correct` (✓ Correct/Pass) / `.verdict-incorrect` (✗ Incorrect/Fail) — icon + word already present; **no verdict color CSS yet** (Engineer adds it).

---

## Verification approach
- **Functional (TestClient, isolated — does not touch the live service):** prefs POST → cookie set → reload → server-rendered `data-*` attributes reflect the saved prefs; cookie format; no-JS fallback. Run against the Engineer's branch code once it lands.
- **CSS inspection (`styles.css`):** confirm theme/text-size/motion rules AND new verdict-color rules exist and are wired to the right selectors.
- **Contrast computation (WCAG 2.1 AA):** verdict color vs. its background (and theme text vs. bg) for **both** light and dark themes; normal text ≥ 4.5:1, large text ≥ 3:1.
- **Markup inspection:** ✓/✗ icon + word retained alongside color (not color-only).
- **Optional (time permitting):** browser render (screenshot) for true visual confirmation of theme + text-size + coloring.

---

## Test cases

### Theme & comfort (TH)
| ID | Case | Method | Pass criteria |
|----|------|--------|---------------|
| TH-01 | Theme selector applies (dark) | TestClient: `POST /prefs theme=dark` → reload | `<html data-theme="dark">`; CSS `html[data-theme="dark"]` overrides vars |
| TH-02 | **Light theme applies (flagged)** | TestClient: `theme=light` → reload | `data-theme="light"` renders; light `:root` vars apply (no dark override) |
| TH-03 | **Text-size selector applies (flagged)** | TestClient: `textsize=lg` → reload | `data-textsize="lg"`; CSS rule present (sm=90%, md=100%, lg=112%) |
| TH-04 | Reduced-motion applies | TestClient: `motion=reduce` → reload | `data-motion="reduce"`; CSS motion-dampening rule present |
| TH-05 | Persists across reload (cookie) | TestClient: set prefs → read `quiz_prefs` cookie → `GET /` with cookie | Cookie = `"theme|textsize|motion"`; server-rendered `data-*` matches saved prefs (no JS) |
| TH-06 | No-JS fallback + first visit | Inspect markup/JS | `data-*` server-rendered from cookie; first visit (no cookie) → sane default + OS `prefers-color-scheme` |
| TH-07 | Regression: dark + reduced motion | TestClient after fix | Dark theme + reduce-motion still apply after the selector fix |
| TH-08 | Theme contrast (AA) | Compute | Light & dark theme text/bg contrast ≥ 4.5:1 (normal text) |

### Right/wrong coloring (CL)
| ID | Case | Method | Pass criteria |
|----|------|--------|---------------|
| CL-01 | Instant-feedback color (practice mode) | CSS + TestClient | `.verdict-correct`/`.verdict-incorrect` in `.feedback-panel` carry color styling |
| CL-02 | Review-verdict color | CSS + TestClient | `.verdict-correct`/`.verdict-incorrect` in review carry color styling |
| CL-03 | **Not color-only** | Markup inspection | ✓/✗ icon + "Correct/Incorrect" (or Pass/Fail) word retained alongside color (feedback + review) |
| CL-04 | **Contrast AA** | Compute | Verdict color vs. background ≥ 4.5:1 (normal) / 3:1 (large), **both** light + dark themes |
| CL-05 | Redundant encoding | Markup inspection | Meaning carried by color + icon + word (≥3 channels); colorblind-safe |

---

## Acceptance criteria
- **AC-1:** Theme / text-size / motion selectors apply visually and persist across reloads (cookie-backed + server-rendered). → TH-01…TH-06
- **AC-2:** Dark mode + reduced-motion regression intact after the fix. → TH-07
- **AC-3:** Color present in instant feedback AND review verdicts. → CL-01, CL-02
- **AC-4:** Verdicts not color-only (icon + word retained). → CL-03
- **AC-5:** Color contrast meets WCAG 2.1 AA in both themes. → TH-08, CL-04

---

## Defect triage (charter #13/#14)
- Severity scale: **blocker / major / minor / trivial**. Only blocker/major block shipping.
- Each defect: local `qa/bugs/BUG-0NN-*.md` (repro / expected / actual / severity / suggested fix) **and** a GitHub issue via `gh issue create` with the matching severity label.
- minor/trivial → post-meeting backlog (record in `design/ui-backlog.md` or QA notes).

## Execution trigger & evidence
- **Trigger:** execute when the Engineer's branch/PR is up (theme selectors + coloring landed).
- **Evidence:** results to `qa/results/polish/verification.{json,md}`; verdict report to PM (PASS/FAIL + counts + defect list with severity + GitHub issue numbers).

## Open items / dependencies
- Engineer's branch/PR pending — execute on landing.
- Exact verdict color values unknown until the fix lands; contrast is computed against whatever ships.
- Browser automation for true visual confirmation is optional; TestClient + CSS inspection is the lightweight default for this window.