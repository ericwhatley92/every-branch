// Show a form field only when it applies: <select data-show-for="relation=parent_of,child_of">
// is shown when the "relation" choice is one of those values. Without this script every field
// is shown (and the server ignores the ones that don't apply). Delegated, so it also works for
// content updated in place (page-swap.js).
(function () {
  "use strict";

  function chosen(form, name) {
    var picked = form.querySelector('[name="' + name + '"]:checked');
    if (picked) return picked.value;
    var field = form.querySelector('select[name="' + name + '"], input[type=hidden][name="' + name + '"]');
    return field ? field.value : "";
  }

  function update(root) {
    (root || document).querySelectorAll("[data-show-for]").forEach(function (el) {
      var form = el.form || el.closest("form");
      if (!form) return;
      var rule = el.getAttribute("data-show-for").split("=");
      var show = rule[1].split(",").indexOf(chosen(form, rule[0])) !== -1;
      var wrap = el.closest(".field") || el;
      wrap.hidden = !show;
    });
  }

  document.addEventListener("change", function (evt) {
    if (evt.target.form && evt.target.form.querySelector("[data-show-for]")) update(evt.target.form);
  });
  document.addEventListener("everybranch:updated", function () { update(); });
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { update(); });
  } else {
    update();
  }
})();
