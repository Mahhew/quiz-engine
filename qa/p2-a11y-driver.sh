#!/usr/bin/env bash
# P2 all-question-types + WCAG 2.1 AA verification driver (QA).
# Steps through a full 8-type quiz (sample_quiz.json, end mode), capturing each
# question region, then asserts per-type structure + accessibility attributes.
# Reproducible: point BASE at any running instance.
#
# Usage: BASE=http://127.0.0.1:8010 bash qa/p2-a11y-driver.sh
set -euo pipefail
BASE="${BASE:-http://127.0.0.1:8010}"
QUIZ="${QUIZ:-sample_quiz.json}"
OUT="${OUT:-qa/results/p2-a11y}"
mkdir -p "$OUT"
PASS=*** FAIL=0
check() { # check <label> <file> <grep-pattern>
  local label="$1" file="$2" pat="$3"
  if grep -qE "$pat" "$file"; then
    printf '  [PASS] %s\n' "$label"; PASS=***
  else
    printf '  [FAIL] %s  (missing: %s)\n' "$label" "$pat"; FAIL=$((FAIL+1))
  fi
}

hr() { printf '\n===== %s =====\n' "$1"; }

hr "start session (quiz=$QUIZ, 8 types, end mode)"
LOC=$(curl -s -D - -o /dev/null -X POST "$BASE/sessions" \
  --data-urlencode "quiz=$QUIZ" --data-urlencode "seed=7" \
  | grep -i '^location:' | tr -d '\r' | awk '{print $2}')
SID="${LOC##*/sessions/}"
echo "session_id=$SID"

# Per-type answer payloads (form field names per templates/questions/*.html).
# Correctness does not affect markup; any valid submit advances.
declare -a TYPE NAMES
TYPE=(single_select multi_select true_false fill_in_the_blank short_answer matching ordering numeric)
NAMES=(q1 q2 q3 q4 q5 q6 q7 q8)

i=0
for t in "${TYPE[@]}"; do
  qid="${NAMES[$i]}"
  html="$OUT/q$((i+1))-$t.html"
  if [ "$i" -eq 0 ]; then
    curl -s "$BASE/sessions/$SID" -o "$html"   # first question via GET
  else
    # advance already happened on previous submit; the response body held next region
    :
  fi
  # Build the per-type form payload
  case "$t" in
    single_select)  ARGS=(--data-urlencode "answer=Mars") ;;
    multi_select)   ARGS=(--data-urlencode "answer=metre" --data-urlencode "answer=second" --data-urlencode "answer=kilogram") ;;
    true_false)     ARGS=(--data-urlencode "answer=true") ;;
    fill_in_the_blank) ARGS=(--data-urlencode "blank=Water" --data-urlencode "blank=dihydrogen monoxide") ;;
    short_answer)   ARGS=(--data-urlencode "answer=carbon dioxide") ;;
    matching)       ARGS=(--data-urlencode "Sodium=Na" --data-urlencode "Iron=Fe" --data-urlencode "Gold=Au") ;;
    ordering)       ARGS=(--data-urlencode "order=cell" --data-urlencode "order=tissue" --data-urlencode "order=organ" --data-urlencode "order=organ system") ;;
    numeric)        ARGS=(--data-urlencode "answer=100") ;;
  esac
  if [ "$i" -gt 0 ]; then
    # For i>0 we must first capture the current question region (GET), then submit.
    curl -s "$BASE/sessions/$SID" -o "$html"
  fi
  # Per-type structural + a11y assertions
  printf '[%s] %s\n' "$qid" "$t"
  check "fieldset.question + data-focus-target" "$html" '<fieldset class="question"[^>]*data-focus-target'
  check "legend (question prompt)" "$html" '<legend>'
  check "aria-live question region" "$html" 'id="question-region" aria-live="polite"'
  check "navigator nav[aria-label]" "$html" '<nav class="question-navigator" aria-label="Question navigator"'
  check "flag button aria-pressed" "$html" 'aria-pressed="(true|false)"'
  check "runner header progressbar" "$html" 'role="progressbar"'
  case "$t" in
    single_select)
      check "radio inputs w/ labels" "$html" '<input type="radio"[^>]*name="answer"'
      check "label for= each radio" "$html" '<label for="opt-q1-' ;;
    multi_select)
      check "checkbox inputs" "$html" '<input type="checkbox"[^>]*name="answer"'
      check "label for= each checkbox" "$html" '<label for="opt-q2-'
      check "partial-credit note" "$html" 'scoring-note' ;;
    true_false)
      check "true/false radios" "$html" 'value="true"'
      check "labels True/False" "$html" '<label for="tf-q3-(true|false)"' ;;
    fill_in_the_blank)
      check "labeled text inputs per blank" "$html" '<label for="blank-q4-'
      check "input name=blank" "$html" 'name="blank"' ;;
    short_answer)
      check "labeled text input" "$html" '<label for="answer-q5"[^>]*>|<input type="text"[^>]*id="answer-q5"'
      check "match-mode note" "$html" 'scoring-note' ;;
    matching)
      check "per-pair labeled selects" "$html" '<select id="match-q6-'
      check "label for= left item" "$html" '<label for="match-q6-' ;;
    ordering)
      check "ordering-list" "$html" 'class="ordering-list"'
      check "move up/down buttons w/ aria-label" "$html" 'data-move="(up|down)"[^>]*aria-label|aria-label="Move[^"]*(up|down)"'
      check "hidden order inputs" "$html" 'name="order"' ;;
    numeric)
      check "labeled number input" "$html" '<input type="number"[^>]*id="answer-q8"'
      check "tolerance note" "$html" 'scoring-note' ;;
  esac
  # Submit this question (advances the session)
  curl -s -X POST "$BASE/sessions/$SID/answer" "${ARGS[@]}" -o "$OUT/submit-q$((i+1)).html"
  i=$((i+1))
done

hr "cross-cutting a11y / keyboard-layer checks"
HOME_HTML="$OUT/home.html"
curl -s "$BASE/" -o "$HOME_HTML"
check "skip link" "$HOME_HTML" 'class="skip-link"[^>]*href="#main"'
check "landmark main#main" "$HOME_HTML" '<main id="main"'
check "nav aria-label=Main" "$HOME_HTML" '<nav aria-label="Main"'
check "prefs form labeled" "$HOME_HTML" 'aria-label="Display preferences"'
check "theme/textsize/motion controls labeled" "$HOME_HTML" '<label for="pref-(theme|size|motion)"'
check "keyboard.js vendored (no CDN)" "$HOME_HTML" '/static/keyboard\.js'
# Ensure no http(s):// external asset refs (refined check below replaces a placeholder)
if grep -qE 'src="https?://' "$HOME_HTML"; then
  printf '  [FAIL] external CDN asset reference present\n'; FAIL=$((FAIL+1))
else
  printf '  [PASS] no external CDN asset reference\n'; PASS=***
fi
check "shortcut help visible" "$HOME_HTML" 'class="shortcut-help"'
check "kbd elements in help" "$HOME_HTML" '<kbd>'

hr "keyboard.js logic wiring (source-level)"
KJS="$OUT/keyboard-js.txt"
curl -s "$BASE/static/keyboard.js" -o "$KJS"
check "number-key handler" "$KJS" '\^\[1-9\]\$'
check "Enter submit handler" "$KJS" 'requestSubmit'
check "arrow reorder handler" "$KJS" 'ArrowUp|ArrowDown'
check "modifier keys ignored" "$KJS" 'ctrlKey|metaKey|altKey'
check "text-field guard" "$KJS" 'isTextField'
QJS="$OUT/quiz-js.txt"
curl -s "$BASE/static/quiz.js" -o "$QJS"
check "htmx focus management on swap" "$QJS" 'htmx:afterSwap'
check "focus target hook" "$QJS" 'data-focus-target'

hr "RESULT"
echo "PASS=$PASS FAIL=$FAIL"
if [ "$FAIL" -eq 0 ]; then echo "VERDICT: ALL A11Y/STRUCTURE CHECKS PASS"; else echo "VERDICT: $FAIL CHECK(S) FAILED"; fi