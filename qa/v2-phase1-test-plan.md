# Quiz Engine — v2 Phase 1 (Session Persistence) — QA Test Plan

**Project:** Quiz Engine — v2 Phase 1: session state capture/restore + resumable persistence + schema-evolution policy
**Status:** v1.0 — planning artifact; derived from `design/v2-plan.md` (Phase 1 deliverables + exit criteria, enablers E1/E3/E4, §4 schema compatibility)
**Author:** Quality Assurance
**Date:** 2026-12-31
**Severity scale:** blocker / major / minor / trivial (charter #13)
**Execution status:** HOLD — planning only; execute on PM GO when Phase 1 is pushed. Do not run verification yet.

## 1. Scope & approach

Verify that Quiz Engine v2 Phase 1 adds session persistence **without changing any v1 behavior**. Phase 1 (per `design/v2-plan.md` §2) delivers: (a) `QuizSession` state capture/restore — `state() → dict` + `QuizSession.restore(quiz, state)` or equivalent; (b) resumable persistence — sessions written as JSON under `sessions/` beside each quiz with atomic writes, surviving process restart, with completed sessions rolling into `results/` as today; (c) a schema-evolution policy doc (E3) in `design/`; (d) everything v1 accepts still validates and runs, CLI unchanged.

Approach: acceptance criteria (§3) mapped to v2-plan sections; test matrix (§4); an evidence-based proof methodology (§5) that demonstrates round-trip and restart rather than asserting them; fixture reuse/extension (§6); execution deferred until GO (§7).

**Grounding in v1:** the v1 `QuizSession` (`src/quiz_engine/session.py`) is a stateful single-pass runner with seeded RNG, injected clock, grade-on-submit, and auto-finish. Phase 1 must preserve all of these while adding capture/restore. Verification therefore checks both the **new** persistence behavior and the **unchanged** v1 behavior.

## 2. Resolved design decisions & planning assumptions (v2-plan → QA interpretation)

| # | v2-plan statement | QA interpretation / test consequence |
|---|-------------------|--------------------------------------|
| 1 | `state() → dict` + `QuizSession.restore(quiz, state)` "(or equivalent)"; API names finalized by Engineer (E1) | Tests target the **behavior contract** (capture → restore → identical state), not exact method names. Adapt invocation to the landed API at handoff. |
| 2 | "Identical state" for round-trip | Must cover the four dimensions the PM named: **questions** (same set + order), **responses** (answers given so far + their normalized scores/feedback), **timing** (elapsed baseline, not reset), **presented order** (seeded RNG order not re-shuffled on restore). |
| 3 | Sessions as JSON under `sessions/` beside each quiz; atomic writes (E4) | Verify file location, valid JSON, and atomicity (no corrupt/partial writes; existing sessions not clobbered). Exact atomic mechanism (temp+rename vs other) confirmed at handoff. |
| 4 | Seeded reproducibility preserved (exit criterion) | Restore must NOT re-shuffle: a restored session presents the same question order it had at capture. Same seed ⇒ same order pre- and post-restore. |
| 5 | Completed sessions roll into `results/` as today | Phase 1 must not change attempt-record location/structure; `results/` behavior is a backward-compat check, not new behavior. |
| 6 | Schema evolution: additive 1.x rules + explicit 2.0 triggers (E3, §4) | This is a **documentation** deliverable — QA verifies the policy doc exists in `design/` and states the additive rules + 2.0 triggers, not code behavior. |
| 7 | Session state is runtime data, not quiz format (v2-plan §3 risk mitigation b) | Session persistence must not mutate quiz JSON files; verify quiz files are byte-stable across a session run. |

## 3. Acceptance criteria (mapped to v2-plan)

- **AC-1 State round-trip (Phase 1, E1):** capture → restore yields an identical session — same question set and presented order, same responses-given-so-far (with normalized scores/feedback), same timing baseline, same settings/seed. Proven by deep-equality of serialized state **and** by identical final reports for the same answer set.
- **AC-2 Resumable persistence (E4):** an in-progress session is written as valid JSON under `sessions/` beside the quiz with atomic writes, and survives a real process restart with zero state loss; a completed session still rolls into `results/` unchanged.
- **AC-3 Seeded reproducibility preserved (exit criterion):** restore does not re-randomize; a restored session continues the captured presented order; re-running with the same seed reproduces the same order.
- **AC-4 Backward compatibility (Phase 1, §4):** every v1 quiz fixture still validates; the v1 unit suite stays green; the v1 library API (`load_quiz`, `score_attempt`, `QuizSession`, `Report`) and CLI (`validate/run/history/export/review`) are unchanged; schema stays 1.x, additive only.
- **AC-5 Schema-evolution policy doc (E3):** a policy doc exists in `design/` stating additive 1.x rules and the explicit 2.0 triggers (rename/remove field, optional→required, answer-shape semantics change).
- **AC-6 Edge cases (PM assignment):** empty session, single-question quiz, timing-expired session, and restore-after-all-answered all capture/restore correctly with no state loss or crash.

## 4. Test case matrix (24 cases)

Prefixes: SP state capture/restore · PR persistence & restart · BC backward compatibility · EC edge cases.

### SP — session state capture/restore (v2-plan Phase 1, E1)

| ID | Test case | Expected | v2-plan ref |
|----|-----------|----------|-------------|
| SP-01 | Capture → restore → deep-equal state | Restored `state()` serializes byte-identically to the captured state (canonical JSON, sorted keys) | Phase 1, E1 |
| SP-02 | Mid-quiz capture → restore → finish | Restore after k answers, submit the rest; final report == fresh full run with same answers (total/by_category/by_section/per-question) | Phase 1, E1 |
| SP-03 | Presented order preserved on restore | Seeded `question_order` identical pre- and post-restore; restore does not re-shuffle | E1 + v1 §6 |
| SP-04 | Timing state preserved | per_question: elapsed continues (remaining budget correct, not reset); per_quiz: whole-quiz elapsed preserved | E1 + v1 §6 |
| SP-05 | `state()` is JSON-serializable | Captured state round-trips through `json.dumps`/`json.loads` losslessly (prerequisite for `sessions/` persistence) | E4 |
| SP-06 | Restore against a mismatched quiz | Clear, defined error (state references a different quiz); no crash, no silent corruption | E1 |
| SP-07 | Double-restore idempotence | Restoring the same state twice yields consistent state; no accumulation/corruption | E1 |

### PR — persistence & restart (E4)

| ID | Test case | Expected | v2-plan ref |
|----|-----------|----------|-------------|
| PR-01 | Session persisted under `sessions/` beside quiz | Valid JSON file at the documented location; content matches captured state | E4 |
| PR-02 | Survival across real process restart | Persist mid-quiz in process A, exit; resume in process B → no state loss; final report == fresh run | E4, exit criterion |
| PR-03 | Completed session rolls into `results/` | On finish, attempt record written to `results/` with v1 structure/location unchanged | Phase 1, E4 |
| PR-04 | Atomic-write integrity | No corrupt/partial session files; a new write never leaves the directory in an invalid state | E4 |
| PR-05 | Cleanup policy | Stale completed sessions prunable (~30 days), open sessions kept; prune API confirmed at handoff | E4 |

### BC — backward compatibility (Phase 1, §4)

| ID | Test case | Expected | v2-plan ref |
|----|-----------|----------|-------------|
| BC-01 | All v1 quiz fixtures still validate | `quiz validate` exit 0 across the full v1 fixture set (incl. `design/schema/quiz.example.json`) | Phase 1, §4 |
| BC-02 | v1 unit suite green | `pytest` — no regressions (exit criterion: "full v1 test suite green") | Phase 1 exit |
| BC-03 | v1 library API unchanged | `load_quiz`, `score_attempt`, `QuizSession` constructor, `Report` fields behave as v1 | Phase 1, E1 |
| BC-04 | CLI unchanged | `validate/run/history/export/review` behave as v1 (incl. exit codes + report structure) | Phase 1 |
| BC-05 | Schema stays 1.x, additive only | Shipped 1.x schema still accepts all v1 quizzes; any new optional field is non-breaking | §4 |
| BC-06 | Session state does not leak into quiz format | Quiz JSON files byte-stable across a session run (runtime ≠ schema) | §3 risk (b) |

### EC — edge cases (PM assignment)

| ID | Test case | Expected | v2-plan ref |
|----|-----------|----------|-------------|
| EC-01 | Empty session (just started, 0 answers) | Capture → restore identical; no crash on empty responses list | E1 |
| EC-02 | Single-question quiz (`single_question.json`) | Full lifecycle + persistence round-trip on the smallest quiz | E1, E4 |
| EC-03 | Timing-expired session | Capture after per_question expiry (auto-advance ⇒ 0), restore preserves the expired timing state (clock not reset) | E1 + v1 §6 |
| EC-04 | Restore after all questions answered | Completed-but-unsubmitted session restores; can be finalized; report identical to fresh run | E1 |
| EC-05 | Corrupt/malformed session file | Loader errors cleanly naming the problem; no crash | E4 |
| EC-06 | Partial/invalid state dict | `restore` rejects malformed state with a clear error (missing keys, wrong types) | E1 |

## 5. Evidence-based verification approach (prove, don't assert)

The PM requires proof of round-trip and restart, not assertion. Methodology:

**Round-trip proof (SP-01/02/03/04):**
1. Drive a `QuizSession` through a known answer prefix with an **injected `FakeClock`** (same technique as v1 SES-01) so timing is deterministic: advance the clock to a known elapsed value before capture.
2. Capture `state()`, serialize canonically (`json.dumps(..., sort_keys=True)`), save as evidence.
3. Restore into a fresh session, capture state again, serialize.
4. **Assert byte-identical serialization** (deep equality) — this proves true round-trip, not merely "no crash."
5. Separately, run the restored session to completion with a fixed answer set AND a fresh session with the same answer set; **deep-compare the two `Report` objects** (total, by_category, by_section, per-question earned/possible/feedback). Identical reports = behavioral equivalence.

**Restart proof (PR-02, the strongest evidence):**
- Two separate OS processes, captured as evidence:
  - **Process A:** create session, answer k of N questions, persist to `sessions/`, print session path + a state hash, exit 0.
  - **Process B:** load the session file, restore, answer the remaining N−k, finish, print the report.
- **Assert:** report matches the expected fresh-run report; the session file is valid JSON; the state hash matches Process A's.
- This demonstrates persistence across a real process boundary (not in-memory), with the actual session JSON + both reports filed in `qa/results/v2-phase1/`.

**Timing proof (SP-04, EC-03):** use `FakeClock` to make elapsed time exact — e.g. per_question 30s, advance clock +10s, capture, restore, advance +5s more, assert the restored session still has 15s of budget on the current question (elapsed preserved, not reset). For EC-03, advance past the limit, capture the auto-advanced (0-point, "time expired") state, restore, assert the expired timing state is preserved.

**Evidence artifacts:** every check records fixture(s), copy-pasteable driver commands, expected vs observed, verdict — filed under `qa/results/v2-phase1/` (session JSON files, state dumps, reports, driver scripts). Verification reproducible from these docs alone (charter: docs mandatory). A v2-phase1 driver script (analogous to the v1 `verify_driver.py`) will be written at execution time.

## 6. Fixtures (`qa/fixtures/`) — reuse & extend

**Reuse (already present, validated in v1):**
- `edge_all_correct.json` / `edge_all_incorrect.json` — mid-quiz capture + report-equivalence (SP-02, EC-04).
- `edge_zero_weight.json` — scoring-stable restore (SP-02 with weights).
- `timing_per_question.json` / `timing_per_quiz.json` — timing-state preservation (SP-04, EC-03).
- `qt_boundaries.json` + `qt_boundaries_responses.json` — all-type restore fidelity (SP-02/03).
- `minimal_valid.json`, `design/schema/quiz.example.json` — backward-compat validation (BC-01).

**New (created for Phase 1):**
- `single_question.json` — one-question quiz for EC-01/EC-02 (empty-session + smallest-quiz lifecycle). **Already added to `qa/fixtures/`.**

**Created at execution time (runtime, not committed fixtures):** session JSON files under `sessions/` and corrupt/malformed session files for EC-05/EC-06 are generated by the driver as part of the test (they are runtime artifacts, per v2-plan §3 risk (b)).

## 7. Execution plan (after PM GO)

1. Confirm the pushed commit; record it as the test environment (charter #11).
2. Run the regression gate first: `pytest` (v1 suite) + re-validate the full v1 fixture set + re-run key v1 e2e (run/export/review) — proves Phase 1 did not break v1 (BC-01…BC-04).
3. Execute the SP/PR/EC matrix via a v2-phase1 driver script (written at execution), using `FakeClock` for deterministic timing.
4. Verify the E3 schema-evolution policy doc exists in `design/` and states additive rules + 2.0 triggers (AC-5) — documentation check.
5. File everything in `qa/results/v2-phase1/`; bug reports (if any) to `qa/bugs/` **and** GitHub issues on `Mahhew/quiz-engine` with severity labels (dual filing per PM directive 2026-12-31).

## 8. Open items to confirm at handoff (non-blocking; flag to PM/Engineer)

1. **API shape** — exact method names/signatures for capture/restore (`state()`/`restore()` or equivalent); tests adapt to what lands (v2-plan E1: "Engineer finalizes names").
2. **Session storage convention** — confirm `sessions/` location + the cleanup/prune API and its ~30-day policy (PR-01, PR-05).
3. **Session identity** — whether state carries a session ID and how it is generated/preserved across restore (E1 mentions "session ID").
4. **Atomic-write mechanism** — confirm temp+rename (or equivalent) so PR-04 asserts the right property.
5. **"Identical state" field set** — confirm the captured fields (order, index, responses, timing baseline, seed, settings) so the SP-01 round-trip assertion is complete.

## 9. Sign-off criteria

QA recommends sign-off when: all 24 cases pass (or failures are minor/trivial with documented workarounds), the v1 regression gate is green, and no unresolved blocker/major defects exist. PM makes the final "done" call (charter #14).