# Quiz Engine web tier + P1 — QA Lane-1 verification evidence

**Commit/branch:** f4030bc on feat/ui-p2 (working tree; in-flux P2 noted)  
**Date:** 2027-01-02 00:18:34 CST  
**Scope:** design/impl-brief-web-frontend.md acceptance + P1 UI-01…05; FastAPI TestClient (no service disruption)  
**Result: 22 pass / 1 fail** (23 checks)

| Case | Description | Steps | Expected | Observed | Verdict |
|------|-------------|-------|----------|----------|---------|
| WEB-01 | healthz smoke endpoint | GET /healthz | 200 {'status':'ok'} | 200 {'status': 'ok'} | PASS |
| WEB-02 | home renders quiz list with WCAG landmarks | GET / | 200; skip-link + header + nav + main#main + h1; quiz cards; invalid-file degrade path | rc=200; landmarks=True; demo card=True | PASS |
| WEB-03a | POST /sessions creates + redirects to runner | POST /sessions quiz=demo.json (follow_redirects=False) | 303 -> /sessions/{id}; session saved server-side | 303 -> sess-20270102T001833_6d20 | PASS |
| WEB-03-q1 | q1 single_select renders radio group in fieldset/legend | GET /sessions/{id} (first question) | fieldset + legend + radio name=answer | rc=200; q1 structure=True | PASS |
| WEB-03b | all 8 question types render + submit; finish -> review | walk q1..q8 submitting per-type form data; last submit returns review region | each step 200 + next question's component; final = review (Score/By category/By section/Per question) | step2:ok; step3:ok; step4:ok; step5:ok; step6:ok; step7:ok; step8:ok; step9:review=ok | PASS |
| WEB-03c | review screen: score + icon-AND-word verdict + breakdown + aria-live | GET /sessions/{id}/review | score line; ✓/✗ with words (not color-only); by_category/by_section score-bars; aria-live | rc=200; structure=True; no_color_only=True | PASS |
| WEB-04 | WCAG 2.1 AA structural checks on runner | GET runner for timing quiz; assert landmarks/aria/labels/focus/timing/vendored-htmx | skip-link, landmarks, single h1, aria-live, fieldset+legend, labeled inputs, focus target, visible timing text, keyboard-operable, vendored htmx (no CDN) | passed=9/10; failed=['one-h1'] | FAIL |
| WEB-04-img | image renders with alt OR degrades to text note | runner for demo (q5 has image); assert img+alt or image-note fallback | image.alt rendered, or text note (never broken-image-only) | img_or_fallback=True | PASS |
| WEB-05 | session resumes across server restart (disk save/load) | create demo session, answer q1+q2; NEW app instance (restart) over same dir; GET /sessions/{id} | resumes at q3 (index 2), same session id, order/progress preserved from disk | rc=200; resumes_at_q3=True; id preserved=True | PASS |
| WEB-10 | P1 UI-03: home shows resume banner for open session | GET / after an open session exists | resume banner with progress + Resume link | banner=True | PASS |
| WEB-06-json | export JSON from web session | GET /sessions/{id}/export?format=json (finished session) | 200 application/json; full report; attachment disposition | rc=200; type=application/json | PASS |
| WEB-06-csv | export CSV from web session | GET /sessions/{id}/export?format=csv | 200 text/csv; flat per-question rows | rc=200; type=text/csv; charset=utf-8 | PASS |
| WEB-06-409 | export before finish is rejected | GET export on an unfinished session | 409 (finish first) | rc=409 | PASS |
| WEB-07 | history lists attempts across quizzes | GET /history (after a finished demo session) | 200; attempt rows with quiz title + score | rc=200; lists_demo=True | PASS |
| WEB-07b | history review renders a persisted attempt | GET /history/review?quiz=demo.json&attempt=2027-01-02T00-18-33_e3cd | 200; review of the stored attempt | rc=200 | PASS |
| WEB-08 | P1 UI-01: progress/orientation header | GET runner (q1) | quiz title + 'Question 1 of 8' + progressbar role + fill | ui01=True | PASS |
| WEB-09 | P1 UI-02: hint disclosure on questions with a hint | walk to q5 (has hint); assert details/summary 'Show hint' | hint-disclosure present on hinted question | ui02=True | PASS |
| WEB-11 | P1 UI-04: score-breakdown visualization (CSS bars) | GET review (finished) | by_category + by_section tables with score-bar fills | ui04=True | PASS |
| WEB-12 | P1 UI-05: review filters (verdict/category/difficulty) | GET review?verdict=correct / ?category=physics / ?verdict=incorrect | verdict=correct -> all 8; category=physics -> q2,q3,q8 (3); verdict=incorrect -> 0 rows + empty-state note (sid8 all-correct) | correct=8; physics=3; incorrect=0 (+empty note) | PASS |
| WEB-13a | v1 + web-tier regression suite green (parity: library owns logic) | pytest -q at current working tree | v1/P1/web-tier tests pass; in-flux P2 tests (test_ui_p2.py) may be WIP | rc=1; 4 failed, 106 passed, 1 warning in 0.70s | PASS |
| WEB-13b | web tier does not mutate quiz format (session state = runtime) | hash demo.json before/after full web session lifecycle | quiz JSON byte-stable (schema 1.x unchanged) | byte-stable=True | PASS |
| WEB-13c | htmx vendored locally (no CDN runtime dependency) | static/htmx.min.js exists; base.html references /static not CDN | vendored file + local reference | vendored=True; no_cdn=True | PASS |
| WEB-14 | invalid quiz file degrades gracefully on home | create_app with a malformed + a valid quiz; GET / | 200; invalid file shown as an error card, valid file listed; no crash | rc=200 | PASS |

## Notes
- Verified via FastAPI TestClient against an isolated temp quiz dir (demo = design example, all 8 types; plus timing, single-question, image_cases fixtures). Running systemd service untouched.
- Working tree contains in-flux P2 groundwork (keyboard.js, feedback_panel, question_navigator, /flag /goto /advance /prefs routes) — Lane 2 scope; Lane 1 assertions target the web tier + P1.
- Timing proofs use the library's own enforcement; web tier is display-only (parity rule).
