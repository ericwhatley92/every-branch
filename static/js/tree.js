// Family tree interactions. Without this script the page still works: every box is a link,
// controls are ordinary GET forms and gaps link to the full "add a relative" form.
// With it: selecting a person opens a side panel, re-centring and view changes swap just the
// tree section in place (with history), the diagram can be dragged and zoomed, and relatives
// can be added from a small dialog without leaving the tree.
(function () {
  "use strict";
  var page = document.querySelector("[data-tree-page]");
  if (!page) return;
  var section = document.querySelector("[data-tree-section]");
  var panel = document.querySelector("[data-tree-panel]");
  var dialog = document.querySelector("[data-quick-add]");
  var status = document.querySelector("[data-tree-status]");
  var treeUrl = page.getAttribute("data-tree-url");
  var ZERO = "00000000-0000-0000-0000-000000000000";
  var selected = null;

  // Links inside the SVG expose href as an SVGAnimatedString, so always read the attribute.
  function hrefOf(a) {
    return new URL(a.getAttribute("href") || a.getAttribute("xlink:href") || "", window.location.href).href;
  }
  function say(text) { if (status) status.textContent = text; }
  function urlFor(attr, id) { return (page.getAttribute(attr) || "").replace(ZERO, id); }

  // --- loading the tree section in place ----------------------------------------------------
  function load(url, push) {
    var target = new URL(url, window.location.href);
    target.searchParams.delete("partial");
    var fetchUrl = new URL(target.href);
    fetchUrl.searchParams.set("partial", "1");
    section.setAttribute("aria-busy", "true");
    return fetch(fetchUrl.href, { headers: { "X-Requested-With": "fetch" }, credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.text();
      })
      .then(function (html) {
        section.innerHTML = html;
        section.removeAttribute("aria-busy");
        if (push) history.pushState({ tree: true }, "", target.pathname + target.search);
        var h1 = section.querySelector("h1");
        if (h1) document.title = h1.textContent + " · Family Tree";
        closePanel();
        initSection();
        document.dispatchEvent(new CustomEvent("everybranch:updated"));
        say(h1 ? "Showing " + h1.textContent : "Tree updated");
      })
      .catch(function () { window.location.href = target.href; });
  }

  function treeLink(params) {
    var u = new URL(treeUrl, window.location.href);
    Object.keys(params).forEach(function (k) { if (params[k]) u.searchParams.set(k, params[k]); });
    return u.href;
  }

  window.addEventListener("popstate", function () { load(window.location.href, false); });

  // Links and forms inside the section stay in place.
  section.addEventListener("click", function (evt) {
    var a = evt.target.closest("a");
    if (!a || evt.defaultPrevented || evt.metaKey || evt.ctrlKey || evt.shiftKey) return;
    if (a.hasAttribute("data-person")) {
      evt.preventDefault();
      openPanel(a);
    } else if (a.hasAttribute("data-gap") && dialog) {
      evt.preventDefault();
      openDialog(a.getAttribute("data-relationship") || "parent", a.getAttribute("data-for"),
        a.getAttribute("data-for-name"));
    } else if (a.hasAttribute("data-tree-link")) {
      evt.preventDefault();
      load(hrefOf(a), true);
    }
  });
  // Double-clicking a person re-centres the tree on them, keeping the current view.
  section.addEventListener("dblclick", function (evt) {
    var a = evt.target.closest("a[data-person]");
    if (!a) return;
    evt.preventDefault();
    if (window.getSelection) window.getSelection().removeAllRanges();  // no highlighted name
    load(treeLink({
      person: a.getAttribute("data-person"), view: current("data-view"),
      generations: current("data-generations"), certain_only: current("data-certain"),
    }), true);
  });
  section.addEventListener("submit", function (evt) {
    var form = evt.target;
    if (!form.matches("[data-tree-controls], [data-tree-search]")) return;
    evt.preventDefault();
    var u = new URL(treeUrl, window.location.href);
    new FormData(form).forEach(function (v, k) { if (v !== "") u.searchParams.set(k, v); });
    load(u.href, true);
  });
  // View/generation changes apply straight away; the Update button remains for no-JS.
  section.addEventListener("change", function (evt) {
    var form = evt.target.closest("[data-tree-controls]");
    if (form) form.requestSubmit ? form.requestSubmit() : form.submit();
  });

  // --- side panel -----------------------------------------------------------------------
  function current(name) {
    var tree = section.querySelector("[data-tree]");
    return tree ? tree.getAttribute(name) : "";
  }
  function openPanel(a) {
    if (!panel) { window.location.href = hrefOf(a); return; }
    var id = a.getAttribute("data-person");
    if (selected) selected.classList.remove("is-selected");
    selected = a.closest(".tree-node");
    if (selected) selected.classList.add("is-selected");
    panel.querySelector("[data-field=name]").textContent = a.getAttribute("data-name");
    panel.querySelector("[data-field=life]").textContent = a.getAttribute("data-life") || "";
    var view = current("data-view") || "ancestors";
    panel.querySelector("[data-action=centre]").href = treeLink({
      person: id, view: view, generations: current("data-generations"),
      certain_only: current("data-certain"),
    });
    panel.querySelector("[data-action=family]").href = treeLink({ person: id, view: "family" });
    panel.querySelector("[data-action=profile]").href = a.getAttribute("data-url");
    var related = panel.querySelector("[data-action=related]");
    if (related) related.href = related.getAttribute("data-base") + "?b=" + encodeURIComponent(id);
    var edit = panel.querySelector("[data-edit-actions]");
    if (edit) {
      edit.hidden = a.getAttribute("data-edit") !== "1";
      edit.setAttribute("data-person", id);
      edit.setAttribute("data-name", a.getAttribute("data-name"));
    }
    resetEditor(a.getAttribute("data-edit") === "1" ? id : null);
    var before = treeBoxes();
    panel.hidden = false;
    page.classList.add("has-panel");
    keepTreePlace(before);
    panel.focus({ preventScroll: true });  // scrolling here would move the box being clicked
  }
  // Opening or closing the panel changes the diagram's width; keep boxes where they are.
  // The browser's own scroll anchoring would fight this, so the tree page does it itself.
  document.documentElement.style.overflowAnchor = "none";
  function treeBoxes() {
    return Array.prototype.map.call(section.querySelectorAll("svg"), function (svg) {
      return { svg: svg, box: svg.getBoundingClientRect() };
    });
  }
  function keepTreePlace(before) {
    before.forEach(function (b) { if (b.svg.keepPlace) b.svg.keepPlace(b.box); });
  }
  function closePanel() {
    if (!panel || panel.hidden) return;
    var before = treeBoxes();
    panel.hidden = true;
    page.classList.remove("has-panel");
    keepTreePlace(before);
    if (selected) {
      selected.classList.remove("is-selected");
      var link = selected.querySelector("a[data-person]");
      selected = null;
      if (link && document.contains(link)) link.focus();
    }
  }
  if (panel) {
    panel.querySelector("[data-panel-close]").addEventListener("click", closePanel);
    panel.addEventListener("keydown", function (evt) { if (evt.key === "Escape") closePanel(); });
    panel.addEventListener("click", function (evt) {
      var a = evt.target.closest("[data-action=centre], [data-action=family]");
      if (a) { evt.preventDefault(); load(hrefOf(a), true); return; }
      var add = evt.target.closest("[data-add]");
      if (add) {
        var edit = panel.querySelector("[data-edit-actions]");
        openDialog(add.getAttribute("data-add"), edit.getAttribute("data-person"),
                   edit.getAttribute("data-name"));
      }
    });
  }

  // --- in-place editor for the selected person ------------------------------------------
  var editor = panel && panel.querySelector("[data-person-editor]");
  var editForm = editor && editor.querySelector("form");
  var editorPerson = null;
  var originals = {};
  var FIELDS = ["given", "middle", "surname", "nickname",
                "birth_date", "birth_place", "death_date", "death_place"];
  // Which "changed" flag each group of fields sets when any of them differs.
  var GROUPS = {
    name: ["given", "middle", "surname"], nickname: ["nickname"],
    birth: ["birth_date", "birth_place"], death: ["death_date", "death_place"],
  };

  function editorField(name) { return editor.querySelector("[data-field=" + name + "]"); }
  function resetEditor(personId) {
    if (!editor) return;
    editorPerson = personId;
    editor.hidden = !personId;
    editor.open = false;
    editor.removeAttribute("data-loaded");
    editForm.reset();
    showEditorErrors([]);
  }
  function showEditorErrors(list) {
    var box = editorField("editor-errors");
    box.textContent = "";
    list.forEach(function (msg) {
      var p = document.createElement("p");
      p.textContent = msg;
      box.appendChild(p);
    });
    box.hidden = list.length === 0;
  }
  function loadEditor() {
    if (!editorPerson || editor.hasAttribute("data-loaded")) return;
    var status = editorField("editor-status");
    status.hidden = false;
    status.textContent = "Loading…";
    var personId = editorPerson;
    fetch(urlFor("data-quick-edit-url", personId), { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (data) {
        if (personId !== editorPerson) return;  // another person was selected meanwhile
        editor.setAttribute("data-loaded", "");
        var names = data.names || {};
        originals = {
          given: names.given || "", middle: names.middle || "",
          surname: names.surname || "", nickname: names.nickname || "",
          birth_date: data.birth.date, birth_place: data.birth.place,
          death_date: data.death.date, death_place: data.death.place,
        };
        FIELDS.forEach(function (f) { editForm.elements[f].value = originals[f]; });
        // Living relatives have no death to record; keep the fields only if one is recorded.
        editor.querySelector("[data-event=death]").hidden =
          data.living && !data.death.date && !data.death.place;
        status.textContent = "Change what's wrong or missing, then suggest it.";
        var list = editorField("editor-links");
        list.textContent = "";
        data.links.forEach(function (link) {
          var li = document.createElement("li");
          var a = document.createElement("a");
          a.href = link.url;
          a.textContent = link.label;
          li.appendChild(a);
          list.appendChild(li);
        });
      })
      .catch(function () { status.textContent = "Couldn't load the details. Try again."; });
  }
  if (editor) {
    editor.addEventListener("toggle", function () { if (editor.open) loadEditor(); });
    editForm.addEventListener("submit", function (evt) {
      evt.preventDefault();
      var body = new FormData(editForm);
      var changed = false;
      Object.keys(GROUPS).forEach(function (key) {
        var differs = GROUPS[key].some(function (f) {
          return (editForm.elements[f].value || "").trim() !== (originals[f] || "");
        });
        if (differs) { body.set(key + "_changed", "1"); changed = true; }
      });
      if (!changed) { showEditorErrors(["Nothing has changed yet."]); return; }
      var button = editForm.querySelector("[type=submit]");
      button.disabled = true;
      fetch(urlFor("data-quick-edit-url", editorPerson), {
        method: "POST", body: body, credentials: "same-origin",
        headers: { "X-Requested-With": "fetch" },
      })
        .then(function (r) {
          var json = (r.headers.get("Content-Type") || "").indexOf("application/json") === 0;
          return json ? r.json() : { errors: ["Something went wrong (" + r.status + "). Please reload the page."] };
        })
        .then(function (data) {
          button.disabled = false;
          if (data.ok) {
            say(data.message);
            flash(data.message);
            if (data.approved) load(window.location.href, false);
            else { editor.open = false; editor.removeAttribute("data-loaded"); }
          } else {
            showEditorErrors(data.errors || ["Something went wrong. Please try again."]);
          }
        })
        .catch(function () {
          button.disabled = false;
          showEditorErrors(["We couldn't save that. Check your connection and try again."]);
        });
    });
  }

  // --- quick-add dialog -------------------------------------------------------------------
  var WORDS = { parent: "a parent", child: "a child", partner: "a husband, wife or partner" };
  // How this person relates to the one being connected (adding a parent: they're a child of).
  var CONNECT_AS = { parent: "child_of", child: "parent_of", partner: "partner_of" };
  function openDialog(relationship, personId, personName) {
    if (!dialog) return;
    var form = dialog.querySelector("form");
    form.reset();
    form.elements.relationship.value = relationship;
    form.elements.person_id.value = personId;
    form.elements.confirm_new.value = "";
    form.setAttribute("action", urlFor("data-quick-add-url", personId));
    var who = personName || "this person";
    dialog.querySelector("[data-field=title]").textContent = "Add " + WORDS[relationship];
    var intro = dialog.querySelector("[data-field=intro]");
    intro.textContent = "Adding " + WORDS[relationship] + " of " + who + ". You don't need to know everything. ";
    var full = document.createElement("a");
    full.href = urlFor("data-add-relative-url", personId);
    full.textContent = "Use the full form";
    intro.appendChild(full);
    // Someone already in the tree: the connect page, with this relationship already chosen.
    dialog.querySelector("[data-field=connect-existing]").href =
      urlFor("data-connect-url", personId) + "?relation=" + CONNECT_AS[relationship];
    showErrors([]);
    dialog.querySelector("[data-field=duplicates]").hidden = true;
    fillOtherParent(relationship, personId);
    if (dialog.showModal) dialog.showModal(); else dialog.setAttribute("open", "");
    form.elements.given.focus();
  }
  // People already in the tree, offered in the pop-up:
  //   adding a child  -> the person's partners, as the child's other parent;
  //   adding a parent -> partners of the person's recorded parents, to connect instead.
  var CHOICES = {
    child: { field: "other-parent", key: "partners", none: "Not recorded, or someone else", pickOne: true },
    parent: { field: "existing-parent", key: "parent_candidates", none: "No, someone new", pickOne: false },
  };
  // Re-apply show-for.js rules and the submit label after the form changes from script.
  function formChanged() {
    var form = dialog.querySelector("form");
    form.dispatchEvent(new CustomEvent("everybranch:form-changed", { bubbles: true }));
    var existing = form.elements.existing_parent;
    var connecting = existing && existing.value && !existing.closest(".field").hidden;
    dialog.querySelector("[data-field=submit]").textContent = connecting ? "Connect" : "Add to the tree";
  }
  if (dialog) {
    dialog.addEventListener("change", function (evt) {
      if (evt.target.name === "existing_parent") formChanged();
    });
  }
  function fillOtherParent(relationship, personId) {
    Object.keys(CHOICES).forEach(function (rel) {
      var wrap = dialog.querySelector("[data-field=" + CHOICES[rel].field + "]");
      wrap.querySelector("select").textContent = "";
      wrap.hidden = true;
    });
    formChanged();
    var spec = CHOICES[relationship];
    if (!spec) return;
    var wrap = dialog.querySelector("[data-field=" + spec.field + "]");
    var select = wrap.querySelector("select");
    fetch(urlFor("data-quick-edit-url", personId), { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (data) {
        var people = data[spec.key] || [];
        if (!people.length || dialog.querySelector("form").elements.person_id.value !== personId) return;
        var none = document.createElement("option");
        none.value = "";
        none.textContent = spec.none;
        select.appendChild(none);
        people.forEach(function (p) {
          var opt = document.createElement("option");
          opt.value = p.id;
          opt.textContent = p.name;
          select.appendChild(opt);
        });
        if (spec.pickOne && people.length === 1) select.value = people[0].id;  // the usual case
        wrap.hidden = false;
        formChanged();
      })
      .catch(function () { /* they can still add someone; connect people later */ });
  }
  function showErrors(list) {
    var box = dialog.querySelector("[data-field=errors]");
    box.textContent = "";
    list.forEach(function (msg) {
      var p = document.createElement("p");
      p.textContent = msg;
      box.appendChild(p);
    });
    box.hidden = list.length === 0;
  }
  function showDuplicates(list) {
    var box = dialog.querySelector("[data-field=duplicates]");
    box.textContent = "";
    var p = document.createElement("p");
    p.className = "notice";
    p.textContent = "Is this someone already in the archive? If so, connect them instead of adding a copy.";
    box.appendChild(p);
    var ul = document.createElement("ul");
    ul.className = "people-list people-list--compact";
    list.forEach(function (d) {
      var li = document.createElement("li");
      li.className = "people-list__item";
      var name = document.createElement("strong");
      name.textContent = d.name + (d.life ? " (" + d.life + ")" : "");
      li.appendChild(name);
      if (d.connect) {
        li.appendChild(document.createTextNode(" — "));
        var a = document.createElement("a");
        a.href = d.connect;
        a.textContent = "Yes, connect this person";
        li.appendChild(a);
      }
      ul.appendChild(li);
    });
    box.appendChild(ul);
    var again = document.createElement("p");
    again.textContent = "If it's someone different, press “Add to the tree” again.";
    box.appendChild(again);
    box.hidden = false;
  }
  if (dialog) {
    var form = dialog.querySelector("form");
    dialog.querySelector("[data-dialog-close]").addEventListener("click", function () { dialog.close(); });
    form.addEventListener("submit", function (evt) {
      evt.preventDefault();
      var button = form.querySelector("[type=submit]");
      button.disabled = true;
      fetch(form.getAttribute("action"), {
        method: "POST", body: new FormData(form), credentials: "same-origin",
        headers: { "X-Requested-With": "fetch" },
      })
        .then(function (r) {
          var json = (r.headers.get("Content-Type") || "").indexOf("application/json") === 0;
          if (json) return r.json();
          if (r.status === 403 || r.status === 404) {
            return { errors: ["You can't add relatives to this person. Try reloading the page."] };
          }
          return { errors: ["Something went wrong (" + r.status + "). Please reload the page and try again."] };
        })
        .then(function (data) {
          button.disabled = false;
          if (data.ok) {
            dialog.close();
            say(data.message);
            flash(data.message);
            load(window.location.href, false);
          } else if (data.duplicates) {
            showErrors([]);
            showDuplicates(data.duplicates);
            form.elements.confirm_new.value = "on";
          } else {
            showErrors(data.errors || ["Something went wrong. Please try again."]);
          }
        })
        .catch(function () {
          button.disabled = false;
          showErrors(["We couldn't save that. Check your connection and try again."]);
        });
    });
  }
  function flash(text) {
    var old = page.querySelector(".tree-flash");
    if (old) old.remove();
    var p = document.createElement("p");
    p.className = "tree-flash notice";
    p.textContent = text;
    page.insertBefore(p, page.firstChild);
    setTimeout(function () { p.remove(); }, 8000);
  }

  // --- pan and zoom ---------------------------------------------------------------------
  function initSection() {
    section.querySelectorAll("[data-tree]").forEach(initZoom);
    var focal = section.querySelector(".tree-node--focal");
    var viewport = section.querySelector(".tree-viewport");
    if (focal && viewport) viewport.classList.add("is-ready");
  }
  function initZoom(root) {
    var svg = root.querySelector("svg");
    if (!svg) return;
    var full = svg.viewBox.baseVal;
    var base = { x: full.x, y: full.y, w: full.width, h: full.height };
    var view = Object.assign({}, base);
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    svg.classList.add("tree-svg--interactive");
    // Show boxes at a readable size: wide trees start around the focal person (at the bottom
    // for ancestors, the top for descendants) rather than shrunk to fit; short trees don't
    // leave a tall empty frame.
    var elW = Math.max(svg.clientWidth || root.clientWidth, 280);
    // Phones: about two boxes across, still readable; wider screens show more of the tree.
    var visibleW = Math.min(base.w, Math.max(elW * 1.25, elW < 600 ? 440 : 640));
    var px = elW / visibleW;  // screen pixels per tree unit
    var elH = Math.min(Math.max(base.h * px, 260), window.innerHeight * 0.72);
    svg.style.height = Math.round(elH) + "px";
    var fitView = { x: base.x, y: base.y, w: base.w, h: base.h };
    view = { x: base.x, y: base.y, w: visibleW, h: elH / px };
    var focal = svg.querySelector(".tree-node--focal");
    if (focal) {
      var m = focal.transform.baseVal.consolidate().matrix;
      var upward = root.getAttribute("data-view") === "ancestors";
      view.x = m.e + 98 - view.w / 2;
      view.y = upward ? m.f + 70 + 24 - view.h : m.f - 24;
    }
    view.x = Math.min(Math.max(view.x, base.x), Math.max(base.x, base.x + base.w - view.w));
    view.y = Math.min(Math.max(view.y, base.y), Math.max(base.y, base.y + base.h - view.h));
    if (view.h > base.h) view.y = base.y - (view.h - base.h) / 2;
    var start = Object.assign({}, view);
    function apply() { svg.setAttribute("viewBox", [view.x, view.y, view.w, view.h].join(" ")); }
    // When the diagram changes size or moves (the side panel opening narrows it, and text above
    // it may wrap onto more lines), keep every box where it was on screen: same zoom, same
    // place under the pointer. Otherwise a selected box jumps away and double-clicking it
    // misses. ``before``: the diagram's box just before the panel code changed the layout.
    var shown = svg.getBoundingClientRect();
    svg.keepPlace = function (before) {
      var prev = before || shown;
      var now = svg.getBoundingClientRect();
      if (!now.width) return;
      if (!prev.width) { shown = now; return; }  // first real layout
      var dx = before ? now.left - before.left : 0;
      var dy = before ? now.top - before.top : 0;
      var resized = Math.abs(now.width - prev.width) >= 1 || Math.abs(now.height - prev.height) >= 1;
      if (!resized && Math.abs(dx) < 1 && Math.abs(dy) < 1) { shown = now; return; }
      // The browser fits the viewBox into the old box, centred: work out that mapping...
      var scale = Math.min(prev.width / view.w, prev.height / view.h);
      var offX = (prev.width - view.w * scale) / 2;
      var offY = (prev.height - view.h * scale) / 2;
      // ...and choose a viewBox that gives the same mapping in the new box.
      view = {
        x: view.x - offX / scale + dx / scale,
        y: view.y - offY / scale,
        w: now.width / scale,
        h: now.height / scale,
      };
      if (Math.abs(dy) >= 1) {
        // Scroll the page back by however far the diagram moved down; whatever scrolling
        // can't take up (at the bottom of the page) is made up inside the diagram.
        var y0 = window.scrollY;
        window.scrollBy(0, dy);
        view.y += (dy - (window.scrollY - y0)) / scale;
      }
      apply();
      shown = svg.getBoundingClientRect();
    };
    if (window.ResizeObserver) new ResizeObserver(function () { svg.keepPlace(); }).observe(svg);
    window.addEventListener("resize", function () { svg.keepPlace(); });
    function zoom(factor, cx, cy) {
      var nw = Math.min(Math.max(view.w * factor, 150), base.w * 4);
      var s = nw / view.w;
      cx = cx === undefined ? view.x + view.w / 2 : cx;
      cy = cy === undefined ? view.y + view.h / 2 : cy;
      view.x = cx - (cx - view.x) * s;
      view.y = cy - (cy - view.y) * s;
      view.w = nw;
      view.h = view.h * s;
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
        else if (action === "reset") {
          // Toggle between the whole tree and the starting view around the focal person.
          var whole = view.w >= fitView.w && view.h >= fitView.h;
          if (whole) view = Object.assign({}, start);
          else {
            var ratio = view.h / view.w;
            view = { x: fitView.x, y: fitView.y, w: fitView.w, h: fitView.w * ratio };
            if (view.h < fitView.h) {
              view.w = fitView.h / ratio; view.h = fitView.h;
              view.x = fitView.x - (view.w - fitView.w) / 2;
            } else view.y = fitView.y - (view.h - fitView.h) / 2;
          }
          apply();
        }
      });
    });
    // The mouse wheel zooms around the pointer while it's over the diagram.
    svg.addEventListener("wheel", function (evt) {
      evt.preventDefault();
      var p = toSvg(evt);
      zoom(evt.deltaY < 0 ? 0.9 : 1.1, p.x, p.y);
    }, { passive: false });
    // One finger (or the mouse) drags; two fingers pinch to zoom around their midpoint.
    var drag = null;
    var moved = false;
    var pointers = {};
    var pinch = null;
    function pinchState() {
      var ids = Object.keys(pointers);
      if (ids.length < 2) return null;
      var a = pointers[ids[0]], b = pointers[ids[1]];
      return { dist: Math.hypot(a.x - b.x, a.y - b.y) || 1,
               mid: toSvg({ clientX: (a.x + b.x) / 2, clientY: (a.y + b.y) / 2 }) };
    }
    svg.addEventListener("pointerdown", function (evt) {
      if (evt.button !== 0) return;
      pointers[evt.pointerId] = { x: evt.clientX, y: evt.clientY };
      if (Object.keys(pointers).length === 2) {
        pinch = pinchState();
        drag = null;
        moved = true;  // a pinch is never a tap
        return;
      }
      drag = { x: evt.clientX, y: evt.clientY, vx: view.x, vy: view.y, id: evt.pointerId };
      moved = false;
    });
    svg.addEventListener("pointermove", function (evt) {
      if (pointers[evt.pointerId]) pointers[evt.pointerId] = { x: evt.clientX, y: evt.clientY };
      if (pinch) {
        var now = pinchState();
        if (now) {
          zoom(pinch.dist / now.dist, pinch.mid.x, pinch.mid.y);
          pinch = pinchState();
        }
        return;
      }
      if (!drag) return;
      var dx = evt.clientX - drag.x, dy = evt.clientY - drag.y;
      if (!moved && Math.abs(dx) + Math.abs(dy) < 5) return;  // a click, not a drag
      if (!moved) { moved = true; svg.setPointerCapture(drag.id); svg.classList.add("is-dragging"); }
      var r = svg.getBoundingClientRect();
      view.x = drag.vx - (dx / r.width) * view.w;
      view.y = drag.vy - (dy / r.height) * view.h;
      apply();
    });
    ["pointerup", "pointercancel", "pointerleave"].forEach(function (t) {
      svg.addEventListener(t, function (evt) {
        delete pointers[evt.pointerId];
        var left = Object.keys(pointers);
        if (pinch && left.length === 1) {
          // Lifting one finger after a pinch: keep panning with the other.
          var p = pointers[left[0]];
          pinch = null;
          drag = { x: p.x, y: p.y, vx: view.x, vy: view.y, id: Number(left[0]) };
          return;
        }
        if (left.length < 2) pinch = null;
        drag = null;
        svg.classList.remove("is-dragging");
      });
    });
    // Swallow the click that ends a drag, so dragging over a box doesn't select it.
    svg.addEventListener("click", function (evt) {
      if (moved) { evt.preventDefault(); evt.stopPropagation(); moved = false; }
    }, true);
    apply();
  }

  history.replaceState({ tree: true }, "", window.location.href);
  initSection();
})();
