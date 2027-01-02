/* Quiz Engine frontend JS — no dependencies, no CDN (local-first).
   Two accessibility/interaction behaviors:
   1. After an htmx swap, move focus to the new question (WCAG: keyboard
      users must not lose their place when the question region swaps).
   2. Ordering questions: move up/down buttons reorder the list rows, so
      form submission order (hidden inputs) reflects the user's order —
      keyboard-accessible, never drag-only. */

document.body.addEventListener("htmx:afterSwap", function (event) {
  var region = event.detail && event.detail.target;
  if (!region || region.id !== "question-region") return;
  var target = region.querySelector("[data-focus-target]") || region;
  target.setAttribute("tabindex", "-1");
  target.focus({ preventScroll: false });
});

document.body.addEventListener("click", function (event) {
  var button = event.target.closest ? event.target.closest("[data-move]") : null;
  if (!button) return;
  var row = button.closest("li");
  var list = row.parentElement;
  if (button.dataset.move === "up" && row.previousElementSibling) {
    list.insertBefore(row, row.previousElementSibling);
  } else if (button.dataset.move === "down" && row.nextElementSibling) {
    list.insertBefore(row.nextElementSibling, row);
  }
});

/* UI-12 print study sheet: any [data-print] control opens the browser
   print dialog; the @media print rules in styles.css shape the sheet. */
document.body.addEventListener("click", function (event) {
  var button = event.target.closest ? event.target.closest("[data-print]") : null;
  if (button) window.print();
});