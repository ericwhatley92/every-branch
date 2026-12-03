// Show a form field only when it applies. On any input, select or textarea:
//   data-show-for="relation=parent_of,child_of"   shown when "relation" is one of those values
//   data-show-for="existing_parent="              shown when "existing_parent" is empty
//   data-show-for="living_status!=living"         shown unless "living_status" is "living"
//   data-show-for="existing_parent=;living_status!=living"   all rules must hold
// A field that is itself hidden counts as empty, so rules can depend on each other. Without
// this script every field is shown (and the server ignores the ones that don't apply).
// Delegated, so it also works for content updated in place; call it again after changing a
// form from script by dispatching "everybranch:updated" or "everybranch:form-changed".
(function () {
  "use strict";

  function wrapOf(el) { return el.closest(".field") || el; }

  function chosen(form, name) {
    var picked = form.querySelector('[name="' + name + '"]:checked');
    var field = picked || form.querySelector(
      'select[name="' + name + '"], input[type=hidden][name="' + name + '"], input[type=text][name="' + name + '"]'
    );
    if (!field || wrapOf(field).hidden) return "";
    return field.value;
  }

  function holds(form, rule) {
    var negate = rule.indexOf("!=") !== -1;
    var parts = rule.split(negate ? "!=" : "=");
    var match = parts[1].split(",").indexOf(chosen(form, parts[0].trim())) !== -1;
    return negate ? !match : match;
  }

  function update(root) {
    // Twice, so a rule that depends on a field shown or hidden by another rule settles.
    for (var pass = 0; pass < 2; pass++) {
      (root || document).querySelectorAll("[data-show-for]").forEach(function (el) {
        var form = el.form || el.closest("form");
        if (!form) return;
        var show = el.getAttribute("data-show-for").split(";").every(function (rule) {
          return holds(form, rule);
        });
        wrapOf(el).hidden = !show;
      });
    }
  }

  document.addEventListener("change", function (evt) {
    if (evt.target.form && evt.target.form.querySelector("[data-show-for]")) update(evt.target.form);
  });
  document.addEventListener("reset", function (evt) {
    setTimeout(function () { update(evt.target); }, 0);  // after the browser resets the values
  }, true);
  document.addEventListener("everybranch:updated", function () { update(); });
  document.addEventListener("everybranch:form-changed", function (evt) { update(evt.target); });
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { update(); });
  } else {
    update();
  }
})();
