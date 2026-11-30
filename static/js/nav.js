// Small-screen helpers.
//
// * <details data-collapse-narrow open> — menus and option panels are open on wide screens
//   and folded away on phones (they're plain <details>, so without JavaScript they simply stay
//   open). Re-applied when content is updated in place.
// * <button data-camera-for="id_upload"> — on phones and tablets, "Take a photo" opens the
//   camera for that file field instead of the file picker.
(function () {
  "use strict";
  var narrow = window.matchMedia("(max-width: 56rem)");

  function collapse(root) {
    (root || document).querySelectorAll("details[data-collapse-narrow]").forEach(function (d) {
      if (d.hasAttribute("data-user-toggled")) return;
      d.open = !narrow.matches;
    });
  }
  // Once someone opens or closes a panel themselves, leave it as they chose.
  document.addEventListener("click", function (evt) {
    var summary = evt.target.closest && evt.target.closest("details[data-collapse-narrow] > summary");
    if (summary) summary.parentElement.setAttribute("data-user-toggled", "");
  });
  collapse();
  if (narrow.addEventListener) {
    narrow.addEventListener("change", function () {
      document.querySelectorAll("details[data-collapse-narrow]").forEach(function (d) {
        d.removeAttribute("data-user-toggled");
      });
      collapse();
    });
  }
  document.addEventListener("everybranch:updated", function () { collapse(); });

  // "Take a photo": only where a camera is likely (touch devices).
  var touch = window.matchMedia("(pointer: coarse)").matches;
  function cameras() {
    document.querySelectorAll("[data-camera-for]").forEach(function (button) {
      var input = document.getElementById(button.getAttribute("data-camera-for"));
      if (!input || !touch) return;
      button.hidden = false;
      if (button.hasAttribute("data-ready")) return;
      button.setAttribute("data-ready", "");
      button.addEventListener("click", function () {
        input.setAttribute("capture", "environment");
        input.click();
        setTimeout(function () { input.removeAttribute("capture"); }, 1000);
      });
    });
  }
  cameras();
  document.addEventListener("everybranch:updated", cameras);
})();
