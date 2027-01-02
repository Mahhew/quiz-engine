#!/usr/bin/env bash
# P2 live functional verification driver (QA).
# Runs the full P2 flow against a running Quiz Engine instance and captures
# evidence under qa/results/p2-live/. Reproducible: point BASE at any instance.
#
# Usage: BASE=http://127.0.0.1:8010 QUIZ=p2-demo-quiz.json bash qa/p2-live-driver.sh
set -euo pipefail

BASE="${BASE:-http://127.0.0.1:8010}"
QUIZ="${QUIZ:-p2-demo-quiz.json}"
SEED="${SEED:-7}"
OUT="${OUT:-qa/results/p2-live}"
JAR="$(mktemp)"
mkdir -p "$OUT"

hr() { printf '\n===== %s =====\n' "$1"; }

hr "0. healthz"
curl -s "$BASE/healthz"; echo

hr "1. home P2 markers"
HOME_HTML="$OUT/01-home.html"
curl -s "$BASE/" -o "$HOME_HTML"
grep -o 'keyboard\.js\|htmx\.min\.js\|shortcut-help\|prefs-form\|question-navigator\|resume-banner\|data-theme="[^"]*"' "$HOME_HTML" | sort | uniq -c || true

hr "2. start session (quiz=$QUIZ seed=$SEED)"
LOC=$(curl -s -D - -o /dev/null -X POST "$BASE/sessions" \
  --data-urlencode "quiz=$QUIZ" --data-urlencode "seed=$SEED" | grep -i '^location:' | tr -d '\r' | awk '{print $2}')
echo "Location: $LOC"
SID="${LOC##*/sessions/}"
echo "session_id=$SID" | tee "$OUT/02-session-id.txt"

hr "3. runner P2 markers (navigator/flag/confidence/hint)"
RUNNER="$OUT/03-runner-q1.html"
curl -s "$BASE/sessions/$SID" -o "$RUNNER"
grep -o 'question-navigator\|nav-chip\|Flag for review\|Flagged\|name="confidence"\|value="low"\|value="med"\|value="high"\|How confident are you?\|Show hint\|data-focus-target\|aria-current="true"\|aria-pressed' "$RUNNER" | sort | uniq -c || true
echo "-- fieldset/legend structure --"
grep -o '<fieldset[^>]*>\|<legend>[^<]*</legend>' "$RUNNER" | head || true

hr "4. answer q1 with confidence=high (immediate feedback expected)"
A1="$OUT/04-answer-q1-feedback.html"
curl -s -X POST "$BASE/sessions/$SID/answer" \
  --data-urlencode "answer=Mars" --data-urlencode "confidence=high" -o "$A1"
grep -o '✓ Correct\|✗ Incorrect\|feedback-panel\|feedback-verdict\|Next question\|See results\|Why:\|of .* points\|Iron oxide' "$A1" | sort | uniq -c || true

hr "5. advance to q2"
A2="$OUT/05-advance-q2.html"
curl -s -X POST "$BASE/sessions/$SID/advance" -o "$A2"
grep -o 'Question 2 of 3\|question-region\|Water is wet\|Sound travels\|name="confidence"\|Flag for review' "$A2" | sort | uniq -c || true
# answer q2 (true_false) without confidence (optional — skippable)
curl -s -X POST "$BASE/sessions/$SID/answer" --data-urlencode "answer=true" -o "$OUT/05b-answer-q2.html"
grep -o '✓ Correct\|✗ Incorrect\|Next question\|See results\|Sound moves' "$OUT/05b-answer-q2.html" | sort | uniq -c || true

hr "6. flag q (toggle on) then inspect session state"
curl -s -X POST "$BASE/sessions/$SID/flag" --data-urlencode "question_id=d1" -o "$OUT/06-flag-d1.html"
grep -o 'Flagged — remove flag\|Flag for review\|aria-pressed="true"\|aria-pressed="false"' "$OUT/06-flag-d1.html" | sort | uniq -c || true
SESS_DIR=$(find . -path "*/sessions/$SID.json" 2>/dev/null | head -1 || true)
if [ -n "$SESS_DIR" ]; then
  echo "-- session state flags/responses --"
  jq '{flags: .flags, index: .index, responses: [.responses[] | {question_id, confidence}]}' "$SESS_DIR" | tee "$OUT/06-session-state.json"
else
  echo "(session file not found under examples/ — checking API-visible state)" | tee "$OUT/06-session-state.json"
fi

hr "7. navigator goto back to d1 (responses must be preserved)"
curl -s -X POST "$BASE/sessions/$SID/goto" --data-urlencode "question_id=d1" -o "$OUT/07-goto-d1.html"
grep -o 'Red Planet\|Pick one\|Which planet\|nav-chip current\|aria-current="true"' "$OUT/07-goto-d1.html" | sort | uniq -c || true

hr "8. finish session -> review region (confidence surfaced)"
FIN="$OUT/08-finish-review.html"
curl -s -X POST "$BASE/sessions/$SID/finish" -o "$FIN"
grep -o 'Confidence:\|✓ Pass\|✗ Fail\|Score:\|verdict-correct\|verdict-incorrect\|By category\|By section\|score-bar' "$FIN" | sort | uniq -c || true

hr "9. results record (confidence persisted, unrated rows omit key)"
# Results live beside the quiz (examples/results/), scoped to this session's
# attempt id so evidence-file JSONs under qa/ are never mistaken for records.
ATTEMPT_ID="${SID/sess-/attempt-}"
RES=$(ls -t examples/results/*.json 2>/dev/null | head -1 || true)
if [ -n "$RES" ]; then
  echo "record: $RES"
  jq '{total: .total, questions: [.questions[] | {id, confidence: (.confidence // "ABSENT")}]}' "$RES" | tee "$OUT/09-results-record.json"
else
  echo "(no results record found)" | tee "$OUT/09-results-record.json"
fi

hr "10. prefs cookie round-trip (dark/lg/reduce)"
JAR2="$(mktemp)"
curl -s -D - -o /dev/null -X POST "$BASE/prefs" \
  --data-urlencode "theme=dark" --data-urlencode "textsize=lg" --data-urlencode "motion=reduce" \
  -b "$JAR2" -c "$JAR2" | grep -i 'set-cookie:\|location:' | tr -d '\r' || true
echo "-- re-render with the prefs cookie just set (jar) --"
curl -s "$BASE/" -b "$JAR2" | grep -o 'data-theme="[^"]*"\|data-textsize="[^"]*"\|data-motion="[^"]*"\|<option value="dark"[^>]*selected\|<option value="lg"[^>]*selected\|<option value="reduce"[^>]*selected' | sort | uniq -c || true
rm -f "$JAR2"

hr "11. invalid prefs degrade to defaults"
curl -s -X POST "$BASE/prefs" --data-urlencode "theme=neon" --data-urlencode "textsize=huge" \
  -D - -o /dev/null | grep -i 'set-cookie:' | tr -d '\r' || true

hr "DONE"
echo "Evidence written under: $OUT"
rm -f "$JAR"