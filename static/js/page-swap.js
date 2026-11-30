// Same-page updates without reloading.
//
// When a form or link leads back to the page you're on (a search, a filter, "Add", "Save",
// "Approve"...), fetch the result in the background and replace just the main content. The
// page doesn't reload, so it doesn't jump to the top, and the header, sidebar and anything
// outside <main> stay exactly as they were. The address bar and Back button keep working.
//
// Anything that goes to a different page navigates normally. Without JavaScript every form
// and link still works as an ordinary page load. Opt out with data-full-reload on a form, link
// or <main>; data-scroll-top (e.g. "Next page") updates in place and then shows the top.
(function () {
  "use strict";
  if (!window.fetch || !window.DOMParser || !window.history.pushState) return;

  var busy = false;

  function main() { return document.getElementById("main"); }
  function samePage(url) {
    return url.origin === location.origin && url.pathname === location.pathname;
  }
  function disabled() {
    var m = main();
    return !m || m.hasAttribute("data-full-reload");
  }
  function loadedScripts() {
    var set = {};
    document.querySelectorAll("script[src]").forEach(function (s) { set[s.src] = true; });
    return set;
  }
  function describeFocus() {
    var el = document.activeElement;
    if (!el || el === document.body || !main().contains(el)) return null;
    return { id: el.id, name: el.getAttribute("name"), value: el.getAttribute("value") };
  }
  function restoreFocus(info) {
    if (!info) return;
    var el = null;
    if (info.id) el = document.getElementById(info.id);
    if (!el && info.name) {
      var sel = "[name='" + info.name.replace(/'/g, "") + "']";
      if (info.value) sel += "[value='" + String(info.value).replace(/'/g, "") + "']";
      el = main().querySelector(sel);
    }
    if (el && el.focus) {
      try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); }
    }
  }
  function swap(html, finalUrl, opts) {
    var doc = new DOMParser().parseFromString(html, "text/html");
    var incoming = doc.getElementById("main");
    if (!incoming || incoming.hasAttribute("data-full-reload")) return false;
    // Scripts the new content needs but this page hasn't loaded yet are added after the swap.
    var have = loadedScripts();
    var missing = [];
    doc.querySelectorAll("script[src]").forEach(function (s) {
      var src = new URL(s.getAttribute("src"), finalUrl).href;
      if (!have[src]) missing.push(src);
    });
    var focus = describeFocus();
    main().innerHTML = incoming.innerHTML;
    if (doc.title) document.title = doc.title;
    if (opts.push) history.pushState({ swapped: true }, "", finalUrl);
    else if (finalUrl !== location.href) history.replaceState({ swapped: true }, "", finalUrl);
    if (opts.scrollTop) main().scrollIntoView({ block: "start" });
    else restoreFocus(focus);
    missing.forEach(function (src) {
      var s = document.createElement("script");
      s.src = src;
      document.body.appendChild(s);
    });
    // Page scripts that work on main's content re-arm themselves on this event.
    document.dispatchEvent(new CustomEvent("everybranch:updated"));
    return true;
  }

  function finish() {
    busy = false;
    document.documentElement.classList.remove("is-updating");
  }

  // Fetch a page and show it: in place when it's this page, otherwise as a normal navigation.
  // The server reports redirects (204 + X-EveryBranch-Location) rather than following them,
  // so the work of a POST is never repeated and one-time messages are shown where they belong.
  var TIMEOUT_MS = 30000;
  var shownUrl = location.pathname + location.search;  // what <main> currently shows

  function showError(text) {
    // Keep everything the person typed; just say what happened, at the top of the page.
    var m = main();
    var old = m.querySelector(".messages--swap");
    if (old) old.remove();
    var box = document.createElement("div");
    box.className = "messages messages--swap";
    box.setAttribute("role", "alert");
    var p = document.createElement("p");
    p.className = "message message--error";
    p.textContent = text;
    box.appendChild(p);
    m.insertBefore(box, m.firstChild);
  }

  function failed(init, url, text) {
    if (init.method === "GET") location.assign(url.href);  // nothing to lose: load it normally
    else showError(text);
  }

  function go(url, init, opts) {
    if (busy) return;
    busy = true;
    document.documentElement.classList.add("is-updating");
    init.credentials = "same-origin";
    init.headers = { "X-Requested-With": "fetch", "X-EveryBranch-Swap": "1" };
    var controller = window.AbortController ? new AbortController() : null;
    var timer = null;
    if (controller) {
      init.signal = controller.signal;
      timer = setTimeout(function () { controller.abort(); }, TIMEOUT_MS);
    }
    fetch(url.href, init)
      .then(function (response) {
        clearTimeout(timer);
        var redirect = response.headers.get("X-EveryBranch-Location");
        if (redirect !== null) {
          var target = new URL(redirect || location.href, url.href);
          if (samePage(target) && !disabled()) {
            finish();
            go(target, { method: "GET" }, { push: init.method === "GET" && opts.push, scrollTop: opts.scrollTop, replace: init.method !== "GET" });
          } else {
            location.assign(target.href);
          }
          return;
        }
        var type = response.headers.get("Content-Type") || "";
        var finalUrl = new URL(response.url || url.href);
        if (type.indexOf("text/html") !== 0 || !samePage(finalUrl)) {
          // A download or something unexpected (e.g. "file too large" from a proxy).
          finish();
          if (response.status === 413) failed(init, finalUrl, "That file is too large to upload here.");
          else failed(init, finalUrl, "Something went wrong (" + response.status + "). Nothing you typed has been lost — please try again.");
          return;
        }
        return response.text().then(function (html) {
          var push = opts.push && init.method === "GET" && finalUrl.href !== location.href;
          var ok = swap(html, finalUrl.href, { push: push, scrollTop: opts.scrollTop });
          finish();
          if (ok) shownUrl = location.pathname + location.search;
          else failed(init, finalUrl, "Something went wrong (" + response.status + "). Nothing you typed has been lost — please try again.");
        });
      })
      .catch(function () {
        clearTimeout(timer);
        finish();
        failed(init, url, "We couldn't reach the archive. Check your connection — nothing you typed has been lost.");
      });
  }

  // Browsers before 2023 ignore the submitter in new FormData(form, submitter), or don't
  // report evt.submitter at all, so remember the last button clicked and add it by hand.
  var submitterSupported = (function () {
    try {
      var f = document.createElement("form");
      var b = document.createElement("button");
      b.name = "probe";
      b.value = "1";
      f.appendChild(b);
      return new FormData(f, b).get("probe") === "1";
    } catch (e) { return false; }
  })();
  var lastClicked = null;
  document.addEventListener("click", function (evt) {
    var b = evt.target.closest && evt.target.closest("button, input[type=submit], input[type=image]");
    lastClicked = b && b.form ? b : null;
  }, true);

  document.addEventListener("submit", function (evt) {
    var form = evt.target;
    if (evt.defaultPrevented || disabled() || form.hasAttribute("data-full-reload")) return;
    if (form.target && form.target !== "_self") return;
    var submitter = evt.submitter || (lastClicked && lastClicked.form === form ? lastClicked : null);
    lastClicked = null;
    var method = ((submitter && submitter.getAttribute("formmethod")) || form.method || "get").toUpperCase();
    var action = new URL((submitter && submitter.getAttribute("formaction")) || form.getAttribute("action") || location.href, location.href);
    if (!samePage(action)) return;
    evt.preventDefault();
    if (busy) return;  // one update at a time (also stops double submits)
    var data;
    if (submitterSupported && submitter) {
      data = new FormData(form, submitter);
    } else {
      data = new FormData(form);
      if (submitter && submitter.name) data.append(submitter.name, submitter.value);
    }
    if (method === "GET") {
      var url = new URL(action.href);
      url.search = new URLSearchParams(data).toString();
      go(url, { method: "GET" }, { push: true, scrollTop: form.hasAttribute("data-scroll-top") });
    } else {
      go(action, { method: "POST", body: data }, { push: false, scrollTop: form.hasAttribute("data-scroll-top") });
    }
  });

  document.addEventListener("click", function (evt) {
    if (evt.defaultPrevented || evt.button !== 0 || evt.metaKey || evt.ctrlKey || evt.shiftKey || evt.altKey) return;
    var a = evt.target.closest && evt.target.closest("a[href]");
    if (!a || disabled() || a.hasAttribute("data-full-reload") || a.hasAttribute("download")) return;
    if (a.target && a.target !== "_self") return;
    var href = a.getAttribute("href");
    if (!href || href.charAt(0) === "#") return;
    var url = new URL(href, location.href);
    if (!samePage(url) || url.hash) return;
    evt.preventDefault();
    go(url, { method: "GET" }, { push: true, scrollTop: a.hasAttribute("data-scroll-top") });
  });

  window.addEventListener("popstate", function () {
    if (disabled()) return;
    // Entries from in-page links (#main) have no state; only refetch when the page itself
    // (path + query) differs from what's on screen, not when just the #fragment changed.
    if (location.pathname + location.search === shownUrl) return;
    go(new URL(location.href), { method: "GET" }, { push: false, scrollTop: false });
  });
  history.replaceState({ swapped: true }, "", location.href);
})();
