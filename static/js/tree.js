// Pan and zoom for the family tree SVG. The tree is fully usable without this script
// (it scrolls, and a list view is offered); this only adds zoom buttons, wheel zoom and drag.
(function () {
  "use strict";
  document.querySelectorAll("[data-tree]").forEach(function (root) {
    var svg = root.querySelector("svg");
    if (!svg) return;
    var full = svg.viewBox.baseVal;
    var base = { x: full.x, y: full.y, w: full.width, h: full.height };
    var view = Object.assign({}, base);
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    svg.classList.add("tree-svg--interactive");

    function apply() {
      svg.setAttribute("viewBox", [view.x, view.y, view.w, view.h].join(" "));
    }
    function zoom(factor, cx, cy) {
      var nw = Math.min(Math.max(view.w * factor, 150), base.w * 4);
      var scale = nw / view.w;
      cx = cx === undefined ? view.x + view.w / 2 : cx;
      cy = cy === undefined ? view.y + view.h / 2 : cy;
      view.x = cx - (cx - view.x) * scale;
      view.y = cy - (cy - view.y) * scale;
      view.w = nw;
      view.h = view.h * scale;
      apply();
    }
    function toSvg(evt) {
      var r = svg.getBoundingClientRect();
      return { x: view.x + ((evt.clientX - r.left) / r.width) * view.w,
               y: view.y + ((evt.clientY - r.top) / r.height) * view.h };
    }

    root.querySelectorAll("[data-zoom]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var action = btn.getAttribute("data-zoom");
        if (action === "in") zoom(0.8);
        else if (action === "out") zoom(1.25);
        else { view = Object.assign({}, base); apply(); }
      });
    });
    svg.addEventListener("wheel", function (evt) {
      evt.preventDefault();
      var p = toSvg(evt);
      zoom(evt.deltaY < 0 ? 0.9 : 1.1, p.x, p.y);
    }, { passive: false });

    var drag = null;
    svg.addEventListener("pointerdown", function (evt) {
      if (evt.target.closest("a")) return;
      drag = { x: evt.clientX, y: evt.clientY, vx: view.x, vy: view.y };
      svg.setPointerCapture(evt.pointerId);
    });
    svg.addEventListener("pointermove", function (evt) {
      if (!drag) return;
      var r = svg.getBoundingClientRect();
      view.x = drag.vx - ((evt.clientX - drag.x) / r.width) * view.w;
      view.y = drag.vy - ((evt.clientY - drag.y) / r.height) * view.h;
      apply();
    });
    ["pointerup", "pointercancel"].forEach(function (t) {
      svg.addEventListener(t, function () { drag = null; });
    });
    apply();
  });
})();
