"""SHIP-IT demo-path verification against the CURRENT working-tree code via
TestClient (the live service instance is stale). Full investor flow:
home -> start -> all 8 question types -> review -> export (json/csv) ->
history, plus P1 items and the P2 items that have landed (theme/comfort,
shortcuts)."""
from urllib.parse import urlencode

from fastapi.testclient import TestClient

from quiz_engine.web import create_app
from quiz_engine.web.app import DEFAULT_QUIZ_DIR

OUT = "/home/mahhew/.hermes/profiles/quality-assurance/cache/scratch/ship_it_tc_results.json"
results = []


def check(name, cond, evidence=""):
    results.append({"check": name, "pass": bool(cond), "evidence": str(evidence)})
    tag = "PASS" if cond else "FAIL"
    print(f"[{tag}] {name}" + (f"  -- {evidence}" if evidence else ""))


app = create_app(DEFAULT_QUIZ_DIR)
client = TestClient(app, follow_redirects=False)


def post_form(url, payload):
    return client.post(url, content=urlencode(payload),
                       headers={"Content-Type": "application/x-www-form-urlencoded"})


# ---- investor flow -------------------------------------------------------
r = client.get("/healthz")
check("FLOW healthz", r.status_code == 200 and r.json().get("status") == "ok", r.text)

r = client.get("/")
check("FLOW home 200", r.status_code == 200, f"status={r.status_code}")
check("FLOW home: quiz card 'Sample Science Quiz'", "Sample Science Quiz" in r.text)
check("FLOW home: WCAG landmarks (header/nav/main)",
      all(t in r.text for t in ("<header", "<nav", "<main")))
check("FLOW home: skip-link present", "skip" in r.text.lower())
# P2 landed items on every screen (base.html): UI-10 theme/comfort + UI-06 shortcuts
check("P2 UI-10 theme/comfort: prefs form + data-* attrs on <html>",
      "prefs-form" in r.text and all(a in r.text for a in ("data-theme=", "data-textsize=", "data-motion=")))
check("P2 UI-06 shortcuts: visible shortcut help", "shortcut-help" in r.text or "Shortcuts" in r.text)

r = post_form("/sessions", {"quiz": "sample_quiz.json", "seed": ""})
check("FLOW start: 303 redirect", r.status_code == 303, f"status={r.status_code}")
sid = r.headers.get("location", "").rstrip("/").split("/")[-1]
check("FLOW start: session id issued", bool(sid), f"location={r.headers.get('location','')}")

home_mid = client.get("/")
check("P1 UI-03 resume banner (home offers in-progress session)",
      home_mid.status_code == 200 and f"/sessions/{sid}" in home_mid.text)

questions = [
    ("single_select", "Red Planet", {"answer": "Mars"}),
    ("multi_select", "base SI", [("answer", "metre"), ("answer", "second"), ("answer", "kilogram")]),
    ("true_false", "Sound travels", {"answer": "true"}),
    ("fill_in_the_blank", "chemical formula", [("blank", "Water"), ("blank", "dihydrogen monoxide")]),
    ("short_answer", "gas do plants", {"answer": "carbon dioxide"}),
    ("matching", "Match each element", {"Sodium": "Na", "Iron": "Fe", "Gold": "Au"}),
    ("ordering", "smallest to largest", [("order", "cell"), ("order", "tissue"), ("order", "organ"), ("order", "organ system")]),
    ("numeric", "boiling point", {"answer": "100"}),
]

for n, (qtype, marker, payload) in enumerate(questions, 1):
    r = client.get(f"/sessions/{sid}")
    check(f"FLOW q{n} {qtype}: runner renders question",
          r.status_code == 200 and marker in r.text, f"status={r.status_code}, marker='{marker}'")
    if n == 1:
        check("P1 UI-01 progress header (Question n of N / progressbar)",
              ("Question" in r.text and " of " in r.text) or "progressbar" in r.text.lower())
    if n == 4:
        check("FLOW q4 image: <img> with alt text", "<img" in r.text and "alt=" in r.text)
    if n == 5:
        check("P1 UI-02 hint disclosure (<details>/<summary>)",
              "<details" in r.text and "hint" in r.text.lower())
    r = post_form(f"/sessions/{sid}/answer", payload)
    check(f"FLOW q{n} {qtype}: answer accepted", r.status_code == 200, f"status={r.status_code}")

check("FLOW finish: auto-finish after last answer (review region)",
      r.status_code == 200 and ("Score" in r.text or "By category" in r.text or "review" in r.text.lower()))

# ---- review --------------------------------------------------------------
r = client.get(f"/sessions/{sid}/review")
check("FLOW review page 200", r.status_code == 200, f"status={r.status_code}")
rev = r.text
check("FLOW review: score shown", "Score" in rev or "score" in rev.lower())
check("FLOW review: by category", "category" in rev.lower())
check("FLOW review: by section", "section" in rev.lower())
check("P1 UI-04 score-breakdown bars", "score-bar" in rev)
check("P1 UI-05 review filters (verdict/category/difficulty)",
      all(k in rev.lower() for k in ("verdict", "category", "difficulty")))
check("FLOW review: verdict text not color-only",
      any(k in rev for k in ("Correct", "Incorrect", "\u2713", "\u2717")))

# ---- export --------------------------------------------------------------
r = client.get(f"/sessions/{sid}/export", params={"format": "json"})
check("FLOW export json 200", r.status_code == 200, f"status={r.status_code}")
try:
    j = r.json()
    check("FLOW export json valid + carries report",
          isinstance(j, dict) and any(k in j for k in ("score", "total", "questions", "report")),
          f"keys={list(j.keys())[:6] if isinstance(j, dict) else type(j)}")
except Exception as e:  # noqa: BLE001
    check("FLOW export json valid", False, repr(e))

r = client.get(f"/sessions/{sid}/export", params={"format": "csv"})
check("FLOW export csv 200", r.status_code == 200, f"status={r.status_code}")
check("FLOW export csv has header + rows", r.text.count("\n") >= 2, f"lines={r.text.count(chr(10))}")

# ---- history -------------------------------------------------------------
r = client.get("/history")
check("FLOW history 200", r.status_code == 200, f"status={r.status_code}")
check("FLOW history lists the attempt",
      r.status_code == 200 and (sid[:8] in r.text or "Sample" in r.text or "Score" in r.text))

# ---- edge: export before finish -> 409 ----------------------------------
r = post_form("/sessions", {"quiz": "sample_quiz.json", "seed": ""})
sid2 = r.headers.get("location", "").rstrip("/").split("/")[-1]
r = client.get(f"/sessions/{sid2}/export", params={"format": "json"})
check("EDGE export-before-finish -> 409", r.status_code == 409, f"status={r.status_code}")

passed = sum(1 for x in results if x["pass"])
summary = {"mode": "TestClient (current code)", "quiz_dir": DEFAULT_QUIZ_DIR,
           "session_id": sid, "total": len(results), "passed": passed,
           "failed": len(results) - passed, "checks": results}
with open(OUT, "w") as f:
    import json as _json
    _json.dump(summary, f, indent=2)
print(f"\n=== SHIP-IT demo-path (current code): {passed}/{len(results)} pass "
      f"({len(results)-passed} fail) ===")
print(f"results -> {OUT}")