/* UI-06 keyboard shortcut layer — vendored vanilla JS, no CDN.
   Complements native keyboard accessibility (Tab/Space/Enter on
   focused controls); never replaces it. */
(function () {
  "use strict";

  function answerForm() {
    // The question form is the one wrapping the question fieldset.
    var fieldset = document.querySelector("#question-region fieldset.question");
    return fieldset ? fieldset.closest("form") : null;
  }

  function isTextField(el) {
    if (!el) return false;
    if (el.tagName === "TEXTAREA") return true;
    if (el.tagName !== "INPUT") return false;
    var type = (el.getAttribute("type") || "text").toLowerCase();
    return ["text", "number", "search", "email", "url", "tel"].indexOf(type) !== -1;
  }

  function moveOrderItem(li, direction) {
    var list = li.parentNode;
    if (direction === "up" && li.previousElementSibling) {
      list.insertBefore(li, li.previousElementSibling);
    } else if (direction === "down" && li.nextElementSibling) {
      list.insertBefore(li.nextElementSibling, li);
    } else {
      return false;
    }
    return true;
  }

  document.addEventListener("keydown", function (event) {
    if (event.ctrlKey || event.metaKey || event.altKey) return;

    // BUG-005: Escape dismisses the shortcut help when it is open,
    // returning focus to the trigger (summary) for keyboard users.
    if (event.key === "Escape") {
      var help = document.querySelector(".shortcut-help");
      if (help && help.open) {
        event.preventDefault();
        help.open = false;
        var summary = help.querySelector("summary");
        if (summary) summary.focus();
      }
      return;
    }

    var active = document.activeElement;
    var typing = isTextField(active);
    var form = active && active.closest ? active.closest("form") : null;

    // "?" toggles the visible shortcut help.
    if (event.key === "?" && !typing) {
      var help = document.querySelector(".shortcut-help");
      if (help) {
        event.preventDefault();
        help.open = !help.open;
      }
      return;
    }
    if (typing) {
      // Enter still submits while typing (made explicit).
      if (event.key === "Enter" && form) {
        event.preventDefault();
        form.requestSubmit();
      }
      return;
    }

    if (event.key === "Enter") {
      var target = form || answerForm();
      if (target && (!active || active.tagName !== "BUTTON")) {
        // A focused button activates natively — don't double-submit.
        event.preventDefault();
        target.requestSubmit();
      }
      return;
    }

    // Arrows reorder items in ordering questions (same semantics as the
    // move buttons); elsewhere native arrow behavior is left untouched.
    var orderList = document.querySelector("#question-region .ordering-list");
    if ((event.key === "ArrowUp" || event.key === "ArrowDown") && orderList
        && !(active && active.tagName === "SELECT")) {
      var item = active && active.closest
        ? active.closest("#question-region .ordering-list li") : null;
      if (!item) {
        item = orderList.querySelector("li");  // default: first item
      }
      if (item && moveOrderItem(item, event.key === "ArrowUp" ? "up" : "down")) {
        event.preventDefault();
        var focusTarget = item.querySelector("button, input, select");
        if (focusTarget) focusTarget.focus();
      }
      return;
    }

    // Number keys select/toggle the nth option (or focus text controls).
    if (/^[1-9]$/.test(event.key)) {
      var scope = answerForm();
      if (!scope) return;
      var controls = scope.querySelectorAll(
        "fieldset.question input[type='radio'], fieldset.question input[type='checkbox']," +
        " fieldset.question select, fieldset.question input[type='text']," +
        " fieldset.question input[type='number']"
      );
      var control = controls[parseInt(event.key, 10) - 1];
      if (!control) return;
      event.preventDefault();
      if (control.type === "radio") {
        control.checked = true;
      } else if (control.type === "checkbox") {
        control.checked = !control.checked;
      } else {
        control.focus();
      }
    }
  });
})();