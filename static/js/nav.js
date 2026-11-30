// The sidebar menu starts collapsed on small screens (it's a <details> element, so it works
// without JavaScript too — just open by default).
(function () {
  "use strict";
  var nav = document.querySelector("[data-side-nav]");
  if (nav && window.matchMedia("(max-width: 56rem)").matches) {
    nav.removeAttribute("open");
  }
})();
