// While prints are being prepared, refresh only the "Your prints" list every few seconds,
// so the rest of the page (and anything being typed) stays put. Without JavaScript the
// <noscript> refresh in the page head does the same job by reloading.
(function () {
  "use strict";
  var DELAY = 5000;
  var timer = null;

  function box() { return document.querySelector("[data-print-jobs]"); }
  function schedule(delay) {
    clearTimeout(timer);
    timer = setTimeout(poll, delay);
  }
  function poll() {
    var el = box();
    if (!el || !el.querySelector("[data-pending]")) return;
    var url = new URL(window.location.href);
    url.searchParams.set("partial", "jobs");
    fetch(url.href, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (html) {
        var current = box();
        if (!current) return;
        current.innerHTML = html;
        if (current.querySelector("[data-pending]")) schedule(DELAY);
      })
      .catch(function () { schedule(DELAY * 3); });
  }
  function start() { if (box()) schedule(DELAY); }
  start();
  // A new print was just queued and the page content was updated in place.
  document.addEventListener("everybranch:updated", start);
})();
