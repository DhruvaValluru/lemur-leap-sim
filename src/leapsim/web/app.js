// Lemur leap simulator page.
// This script only PAINTS. Every number, every pose and every polygon arrives from the Python
// side (/api/reference and /api/analyze). Each animal comes as "drawing.pack": the key poses of
// leapsim.lemur as lists of polygon points, the same lists the GIF and the MP4 are painted from.
// What this file does with them: unpacking (the integers arrive as base64 varints), world-to-pixel
// scaling, and a straight-line blend between two neighbouring key poses (same shape, same point)
// so playback is smooth. Python places the key poses densely enough that this blend stays within
// a small, tested distance of the exact pose (lemur.key_times). There is no model formula and no
// pose calculation here.
// Text that came from a file or a form is put on the page with textContent or drawn on a
// canvas, never parsed as markup.
"use strict";

(function () {
  var MAX = "max_estimate";                        // Model C, the headline (numbers from leapsim.maxleap)
  var EARLIER = ["force_limited", "B", "A"];       // the earlier hypotheses, kept as documented failures
  var MODEL_ORDER = [MAX].concat(EARLIER);         // display order: the maximum estimate first
  var DRAW_ORDER = ["A", "B", "force_limited", MAX];   // drawn last = on top (Python decides which exist)
  var VIEWS = ["closeup", "models", "versus"];
  var THEMES = ["light", "dark"];
  var TABS = ["sim", "bones"];
  var HOLD_S = 0.8;                                // wall-clock pause on the last frame (recording)
  var MAX_BAR_GROUPS = 40;
  var SCRUB_MAX = 1000;
  var RECORD_TYPES = [["video/mp4;codecs=avc1.42E01E", "mp4"], ["video/webm;codecs=vp9", "webm"],
    ["video/webm;codecs=vp8", "webm"], ["video/webm", "webm"]];
  var INVALID_DEMO = "name,mass_kg,L1_mm,L2_mm,L3_mm\nfine,1.0,100,100,40\nheavy,lots,100,100,40\nlongfoot,2.0,100,100,4000\n";

  var $ = function (id) { return document.getElementById(id); };
  var params = new URLSearchParams(window.location.search);
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  var state = {
    meta: null,          // labels, colours, limits (from /api/reference)
    reference: null,     // reference lemur numbers
    result: null,        // last /api/analyze answer, or null
    scene: null,         // the scene being drawn
    actors: [],          // scene actors prepared for painting
    view: "closeup",     // closeup | models | versus
    focus: "reference",  // which animal the close-up shows
    visible: { A: true, B: true, force_limited: true, max_estimate: true },
    theme: "light",
    smMass: "real",     // same muscle, different bones: real | common body mass
    css: {},
    speed: 0.25,
    playing: false,
    clip: 0,             // position in the clip, 0..1
    held: 0,
    lastTick: null,
    source: null,        // {kind: "file", file, name} or {kind: "rows", rows}
    manualRows: [],
    framesRow: null,
    sort: { col: "row", dir: 1 },
    recorder: null,
    queue: Promise.resolve(),  // requests run one after another; none is dropped
    tab: "sim",          // sim | bones
    inputs: null,        // last /api/inputs answer (what Models A and B were built from)
    inputsC: null,       // the crouch fraction that answer was made for
    banimal: null,       // animal shown on the Bones and inputs tab
    bmodel: "C",         // model whose chain of numbers is shown there (C = the maximum estimate)
    shownAnimal: null,
    imageWaits: []       // one promise per picture of the tab: settled when it has loaded or failed
  };

  // ---------- small helpers ----------
  function el(tag, opts, children) {
    var node = document.createElement(tag);
    opts = opts || {};
    if (opts.cls) { node.className = opts.cls; }
    if (opts.text !== undefined) { node.textContent = String(opts.text); }
    if (opts.attrs) {
      Object.keys(opts.attrs).forEach(function (k) { node.setAttribute(k, String(opts.attrs[k])); });
    }
    (children || []).forEach(function (c) { if (c) { node.appendChild(c); } });
    return node;
  }
  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }
  function fmt(x, digits) {
    return (typeof x === "number" && isFinite(x)) ? x.toFixed(digits) : "n/a";
  }
  function clip(text, n) {
    text = String(text);
    return text.length <= n ? text : text.slice(0, n - 1) + "…";
  }
  function clamp(x, lo, hi) { return Math.max(lo, Math.min(hi, x)); }
  function cssVar(name, fallback) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fallback;
  }
  function colour(key) {
    return (state.theme === "dark" ? state.meta.model_colours_dark : state.meta.model_colours)[key];
  }
  function shortLabel(key) { return state.meta.model_short[key]; }
  // The numbers of one model for one animal (owner = the reference or a result row). The maximum
  // estimate travels as owner.max_estimate; its central leap has the same fields as the others.
  // null when the animal has no estimate.
  function modelOf(owner, key) {
    if (key !== MAX) { return owner.models[key]; }
    var est = owner.max_estimate;
    return (est && est.status === "ok") ? est.central : null;
  }
  function currentC() { return parseFloat($("crouch").value).toFixed(2); }
  function plural(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }
  function checkRadio(name, value) {
    document.querySelectorAll('input[name="' + name + '"]').forEach(function (r) { r.checked = (r.value === value); });
  }
  function saveBlob(blob, name) {
    var url = URL.createObjectURL(blob);
    var a = el("a", { attrs: { href: url, download: name } });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  // ---------- theme ----------
  function setTheme(theme) {
    state.theme = THEMES.indexOf(theme) >= 0 ? theme : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    state.css = {
      ink: cssVar("--ink", "#1f2420"), muted: cssVar("--muted", "#555c56"), surface: cssVar("--surface", "#fffdf8"),
      line: cssVar("--line", "#d6cfbf"), strong: cssVar("--strong-line", "#8f8672")
    };
    var button = $("theme");
    button.textContent = state.theme === "dark" ? "Light theme" : "Dark theme";
    button.setAttribute("aria-pressed", state.theme === "dark" ? "true" : "false");
    if (state.meta) { paintSwatches(); }
    if (state.reference) { renderTiles(); }
    layoutAndDraw();
    renderResults();
    drawSameMuscle();
    drawLeg();
  }

  // ---------- talking to the Python side ----------
  function getJson(url, options) {
    return fetch(url, options).then(function (resp) {
      return resp.json().then(function (data) { return { ok: resp.ok, status: resp.status, data: data }; });
    });
  }
  var UNREACHABLE = { problems: [{ message: "Could not reach the local server. Is python -m leapsim.app still running?" }] };

  function loadReference(autoplay) {
    setStatus("Calculating the reference lemur…");
    return getJson("/api/reference?c=" + encodeURIComponent(currentC())).then(function (r) {
      if (!r.ok) { showErrors(r.data); setStatus(""); return false; }
      hideErrors();
      state.meta = r.data;
      state.reference = r.data.reference;
      state.result = null;
      buildLegend();
      renderLimitsHint();
      setScene(r.data.scene, autoplay);
      renderReference(r.data.reference, r.data.notes);
      renderResults();
      setStatus("");
      setDrop("idle", "or drop it here");
      return true;
    }).catch(function () {
      setStatus("");
      showErrors(UNREACHABLE);
      return false;
    });
  }

  // Requests are queued: one made while another is in flight (for example a crouch change)
  // runs afterwards with the slider value and the table of that moment. Resolves true on success.
  function analyse(autoplay) {
    var next = state.queue.then(function () { return analyseNow(autoplay); });
    state.queue = next.catch(function () { return false; });
    return next;
  }

  function requestFor(path) {
    var src = state.source;
    if (src.kind === "file") {
      var q = "?c=" + encodeURIComponent(currentC()) + "&filename=" + encodeURIComponent(src.name);
      if (state.framesRow !== null) { q += "&frames_row=" + encodeURIComponent(state.framesRow); }
      return fetch(path + q, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: src.file });
    }
    var payload = { rows: src.rows, c: currentC() };
    if (state.framesRow !== null) { payload.frames_row = state.framesRow; }
    return fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  }

  function analyseNow(autoplay) {
    var src = state.source;
    if (!src) { return loadReference(autoplay); }
    setStatus("Calculating…");
    if (src.kind === "file") { setDrop("busy", "Reading " + src.name + "…"); }
    return requestFor("/api/analyze").then(function (resp) {
      return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
    }).then(function (r) {
      if (!r.ok) {
        showErrors(r.data, src.kind === "file" ? src.name : null);
        setStatus("");
        if (src.kind === "file") { setDrop("error", src.name + " could not be used. The reasons are listed below."); }
        return false;
      }
      hideErrors();
      state.result = r.data;
      state.reference = r.data.reference;
      setScene(r.data.scene, autoplay);
      renderReference(r.data.reference, r.data.notes);
      renderResults();
      var what = src.kind === "file" ? src.name : "typed in";
      setStatus(plural(r.data.n_rows, "animal") + " analysed (" + what + "), c = " +
        fmt(r.data.c, 2) + (r.data.ignored_columns.length ? ". Columns not used: " + r.data.ignored_columns.join(", ") : "") +
        ". The results are below.");
      if (src.kind === "file") { setDrop("done", src.name + ": " + plural(r.data.n_rows, "animal") + " read"); }
      return true;
    }).catch(function () {
      setStatus("");
      showErrors(UNREACHABLE);
      if (src.kind === "file") { setDrop("error", "The server did not answer."); }
      return false;
    });
  }

  function setStatus(text) { $("status").textContent = text; }
  function setDrop(stateName, text) {
    $("drop").setAttribute("data-state", stateName);
    $("drop-sub").textContent = text;
  }
  function hideErrors() { $("errors").hidden = true; clear($("error-list")); }
  function showErrors(data, fileName) {
    var list = $("error-list");
    clear(list);
    $("errors-title").textContent = fileName ? clip(fileName, 60) + " could not be used" : "That could not be used";
    var problems = (data && data.problems && data.problems.length) ? data.problems
      : [{ message: (data && data.error) || "The request failed." }];
    problems.forEach(function (p) {
      var where = "", message = String(p.message || "");
      if (p.row !== null && p.row !== undefined) { where = "Row " + p.row; }
      if (p.column) { where += (where ? " · " : "Column ") + p.column; }
      var prefix = (p.row !== null && p.row !== undefined ? "row " + p.row + ", " : "") + (p.column ? "column " + p.column + ": " : "");
      if (prefix && message.indexOf(prefix) === 0) { message = message.slice(prefix.length); }
      var item = el("li");
      if (where) { item.appendChild(el("span", { cls: "where", text: where })); }
      item.appendChild(el("span", { text: message }));
      list.appendChild(item);
    });
    $("errors").hidden = false;
  }

  // ---------- text around the animation ----------
  function buildLegend() {
    var box = $("legend");
    if (box.dataset.built) { return; }
    box.dataset.built = "1";
    MODEL_ORDER.forEach(function (key) {
      var input = el("input", { attrs: { type: "checkbox", id: "show-" + key } });
      input.checked = state.visible[key];
      input.addEventListener("change", function () {
        state.visible[key] = input.checked;
        if (!MODEL_ORDER.some(function (k) { return state.visible[k]; })) {
          state.visible[key] = true; input.checked = true;   // keep at least one
        }
        layoutAndDraw();
      });
      var sw = el("span", { cls: "swatch", attrs: { "data-model": key } });
      box.appendChild(el("label", { attrs: { for: "show-" + key } }, [input, sw, el("span", { text: shortLabel(key) })]));
    });
    paintSwatches();
  }
  function paintSwatches() {
    document.querySelectorAll(".swatch[data-model]").forEach(function (sw) {
      sw.style.backgroundColor = colour(sw.getAttribute("data-model"));
    });
  }

  function renderLimitsHint() {
    var lim = state.meta.limits;
    $("limits-hint").textContent = (lim.xlsx ? "CSV or Excel" : "CSV") + ", up to " + lim.max_rows + " animals and " +
      Math.round(lim.max_body_bytes / (1024 * 1024)) + " MB. Each leg part " + lim.segment_range_mm[0] + " to " +
      lim.segment_range_mm[1] + " mm, mass " + lim.mass_range_kg[0] + " to " + lim.mass_range_kg[1] + " kg." +
      (lim.xlsx ? "" : " Excel files need the optional extra: pip install -e \".[excel]\" in the project folder.");
    var slider = $("crouch");
    slider.min = lim.c_min.toFixed(2);
    slider.max = lim.c_max.toFixed(2);
    // Excel files are offered only when the Python side says it can read them
    $("file").setAttribute("accept", lim.xlsx ? ".csv,.txt,.xlsx,text/csv" : ".csv,.txt,text/csv");
    $("file-what").textContent = lim.xlsx ? "Choose a CSV or Excel (.xlsx) file" : "Choose a CSV file";
    // the kinds of animal the Python side knows a muscle fraction rule for
    var groups = $("m-group");
    if (groups.options.length === 1) {
      lim.taxon_groups.forEach(function (g) { if (g !== "other") { groups.appendChild(el("option", { text: g, attrs: { value: g } })); } });
      $("group-list").textContent = lim.taxon_groups.join(", ");
      $("m-f").setAttribute("title", "Between " + lim.muscle_fraction_range[0] + " and " + lim.muscle_fraction_range[1]);
    }
  }

  function userRow() {
    if (!state.result || !state.scene || state.scene.user_row === null) { return null; }
    var found = null;
    state.result.rows.forEach(function (r) { if (r.row === state.scene.user_row) { found = r; } });
    return found;
  }

  function renderTiles() {
    var ref = state.reference, mine = userRow();
    var tiles = $("tiles");
    clear(tiles);
    EARLIER.forEach(function (key) {
      var m = ref.models[key];
      var big = el("p", { cls: "big", text: fmt(m.max_range_m, 2) }, []);
      big.appendChild(el("small", { text: "m leap" }));
      var tile = el("div", { cls: "tile" }, [
        el("p", { cls: "who", text: state.meta.model_labels[key] }),
        big,
        el("p", { cls: "detail", text: "Push force " + fmt(m.k, 1) + " body weights, take-off " +
          fmt(m.takeoff_speed_ms, 2) + " m/s at " + fmt(m.best_angle_deg, 1) + "°, straight-up jump " +
          fmt(m.max_vertical_rise_m, 2) + " m." })
      ]);
      if (key !== "force_limited") {
        // the same rule as the row warnings under the results table: more than the top of the published peak range
        // (the limit and the published range are numbers from Python; this only compares)
        tile.appendChild(el("p", { cls: "flag", text: m.k > state.meta.k_peak_limit
          ? "Bushbaby calibration: this push force is not believable, distance too long."
          : (m.max_range_m > ref.published_range.max_m
            ? "Bushbaby calibration: the distance is beyond the published lab jumps."
            : "Bushbaby calibration.") }));
      } else {
        tile.appendChild(el("p", { cls: "flag", text: "Assumption: a published peak force is used as the mean force." }));
      }
      if (ref.verdicts && ref.verdicts[key]) { tile.appendChild(el("p", { cls: "verdict", text: ref.verdicts[key] })); }
      if (mine) {
        tile.appendChild(el("p", { cls: "yours", text: mine.name + ": " + fmt(mine.models[key].max_range_m, 2) + " m" }));
      }
      tile.style.borderTopColor = colour(key);
      tiles.appendChild(tile);
    });
  }

  // The headline: the estimated maximum leap of the lemur, and of the chosen animal of the table.
  // Every number and sentence is written by Python (leapsim.maxleap); this only places them.
  function maxCard(who, est, labLine) {
    var card = el("div", { cls: "max-card" }, [el("p", { cls: "who", text: who })]);
    card.style.borderLeftColor = colour(MAX);
    if (est.status === "ok") {
      var big = el("p", { cls: "big", text: "about " + fmt(est.range_m.central, 1) });
      big.appendChild(el("small", { text: "m, standing leap" }));
      card.appendChild(big);
      card.appendChild(el("p", { cls: "range", text: "range " + fmt(est.range_m.low, 1) + " to " + fmt(est.range_m.high, 1) +
        " m  (low " + fmt(est.range_m.low, 2) + ", central " + fmt(est.range_m.central, 2) + ", high " + fmt(est.range_m.high, 2) + ")" }));
      if (labLine) { card.appendChild(el("p", { cls: "lab", text: labLine })); }
      card.appendChild(el("p", { cls: "detail", text: "Straight up: about " + fmt(est.rise_m.central, 1) + " m (" +
        fmt(est.rise_m.low, 2) + " to " + fmt(est.rise_m.high, 2) + " m). Central inputs: muscle fraction " + est.central.f +
        " of body mass, muscle work " + est.central.w + " J per kg, take-off " + fmt(est.central.takeoff_speed_ms, 2) +
        " m/s at " + fmt(est.central.best_angle_deg, 1) + "°." }));
    } else {
      card.appendChild(el("p", { cls: "none", text: "No estimate" }));
    }
    var flags = el("ul");
    est.flags.forEach(function (f) { flags.appendChild(el("li", { text: f })); });
    card.appendChild(flags);
    return card;
  }
  function renderHeadline() {
    var ref = state.reference, info = state.meta.maxleap, mine = userRow(), a = ref.animal;
    $("headline-explain").textContent = info.explanation + " " + info.elastic;
    var cards = $("max-cards");
    clear(cards);
    cards.appendChild(maxCard("The lemur: one measured " + a.common_name + ", " + a.name + " (" + a.mass_kg +
      " kg, leg " + fmt(a.L_m * 1000, 0) + " mm)", ref.max_estimate, info.lab_line));
    if (mine) { cards.appendChild(maxCard("Your animal: " + clip(mine.name, 60) + " (" + mine.mass_kg + " kg, leg " +
      fmt(mine.L_m * 1000, 0) + " mm)", mine.max_estimate)); }
    $("max-validation").textContent = info.validation_line;
    var list = $("max-checks");
    clear(list);
    info.validation.forEach(function (v) { list.appendChild(el("li", { text: v.sentence })); });
    list.appendChild(el("li", { text: info.rule }));
    list.appendChild(el("li", { text: "Full account: " + info.report + ". Published inputs with their quotes and links: " +
      info.file + " (" + info.n_published_rows + " rows)." }));
  }

  // Same muscle, different bones: every number and sentence comes from Python (leapsim.bonecompare).
  // The measured animals come with the page data; the animals of the user's table carry their own.
  var SM_COLOURS = { light: { energy: "#2a78d6", power: "#eb6834", force: "#1baf7a" },
    dark: { energy: "#3a88e6", power: "#ee7340", force: "#1baf7a" } };
  function sameMuscleInfo() {
    if (!state.meta || !state.meta.same_muscle) { return null; }
    var info = {}, base = state.meta.same_muscle, now = state.result ? state.result.same_muscle : null;
    Object.keys(base).forEach(function (k) { info[k] = base[k]; });
    // an analysis brings the parts that change with the crouch fraction (paragraph, measured animals)
    if (now) { Object.keys(now).forEach(function (k) { info[k] = now[k]; }); }
    return info;
  }
  function sameMuscleLines(info) {
    var which = state.smMass, lines = [];
    info.animals.forEach(function (a) { lines.push({ name: a.name, v: a.same_muscle[which], mine: false }); });
    if (state.result) {
      state.result.rows.forEach(function (r) {
        if (r.same_muscle) { lines.push({ name: r.name, v: r.same_muscle[which], mine: true }); }
      });
    }
    return lines;
  }
  function renderSameMuscle() {
    var info = sameMuscleInfo();
    if (!info) { return; }
    $("sm-muscle").textContent = info.muscle_line;
    $("sm-mass-note").textContent = info.mass_note[state.smMass] + (info.rows_note ? " " + info.rows_note : "");
    $("sm-meaning").textContent = info.paragraph;
    var msgs = $("sm-messages"); clear(msgs);
    info.messages.forEach(function (m) { msgs.appendChild(el("li", { text: m })); });
    var notes = $("sm-assumptions"); clear(notes);
    [info.can_see, info.cannot_see].concat(info.assumptions).forEach(function (t) { notes.appendChild(el("li", { text: t })); });
    notes.appendChild(el("li", { text: "Full account: " + info.report + ". Numbers: " + info.file + "." }));

    var table = $("sm-table"); clear(table);
    var head = el("tr");
    [["animal", "", "left"], ["body mass", "kg"], ["leg length", "mm"], ["relative leg", "m per kg^⅓"]].concat(
      info.limits.map(function (k) { return [info.limit_labels[k], "m"]; }),
      [["leap = smallest", "m"], ["binding limit", "", "left"], ["energy budget", "J"]]).forEach(function (c) {
      var th = el("th", { text: c[0], cls: c[2] || "", attrs: { scope: "col" } });
      if (c[1]) { th.appendChild(el("small", { text: c[1] })); }
      head.appendChild(th);
    });
    table.appendChild(el("thead", null, [head]));
    var body = el("tbody");
    var lines = sameMuscleLines(info);
    lines.forEach(function (line) {
      var v = line.v, tr = el("tr", { cls: line.mine ? "" : "reference" });
      tr.appendChild(el("th", { text: clip(line.name, 60) + (line.mine ? " (your table)" : ""), attrs: { scope: "row" } }));
      tr.appendChild(el("td", { cls: "num", text: fmt(v.mass_kg, 3) }));
      tr.appendChild(el("td", { cls: "num", text: fmt(v.L_m * 1000, 1) }));
      tr.appendChild(el("td", { cls: "num", text: fmt(v.rel_leg_length, 3) }));
      info.limits.forEach(function (k) {
        var x = v[k + "_m"];
        tr.appendChild(el("td", { cls: "num" + (v.binding === k ? " binding" : ""), text: x === null ? "left out" : fmt(x, 2) }));
      });
      tr.appendChild(el("td", { cls: "num leap", text: fmt(v.leap_m, 2) }));
      tr.appendChild(el("td", { cls: "left", text: info.limit_labels[v.binding] }));
      tr.appendChild(el("td", { cls: "num", text: fmt(v.energy_J, 1) }));
      body.appendChild(tr);
    });
    table.appendChild(body);
    drawSameMuscle();
  }
  function drawSameMuscle() {
    var info = sameMuscleInfo();
    if (!info) { return; }
    var canvas = $("sm-bars"), ctx = canvas.getContext("2d"), css = state.css;
    var width = Math.max(320, canvas.parentNode.clientWidth);
    var all = sameMuscleLines(info), lines = all.slice(0, MAX_BAR_GROUPS), keys = info.available;
    var cols = SM_COLOURS[state.theme === "dark" ? "dark" : "light"];
    var labelW = Math.min(250, Math.max(130, width * 0.26)), right = 190, topPad = 34, barH = 12, gap = 3, groupGap = 16;
    var groupH = keys.length * (barH + gap) - gap + groupGap;
    var height = topPad + lines.length * groupH + 34;
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    canvas.style.height = height + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = css.surface; ctx.fillRect(0, 0, width, height);
    var lx = labelW;
    ctx.font = "12px system-ui, sans-serif"; ctx.textBaseline = "alphabetic"; ctx.textAlign = "left";
    keys.forEach(function (k) {
      ctx.fillStyle = cols[k]; roundRect(ctx, lx, 8, 12, 12, 3); ctx.fill();
      ctx.fillStyle = css.ink; ctx.fillText(info.limit_labels[k], lx + 17, 19);
      lx += 17 + ctx.measureText(info.limit_labels[k]).width + 18;
    });
    ctx.strokeStyle = css.ink; ctx.lineWidth = 2; ctx.strokeRect(lx + 1, 9, 22, 10);
    ctx.fillStyle = css.ink; ctx.fillText("outlined = the smallest: this is the leap", lx + 30, 19);
    var top = 0;
    lines.forEach(function (l) { keys.forEach(function (k) { top = Math.max(top, l.v[k + "_m"]); }); });
    var plotW = width - labelW - right, scale = plotW / top;
    var step = niceStep(scale), digits = step < 0.1 ? 2 : (step < 1 ? 1 : 0);
    var axisY = topPad + lines.length * groupH - groupGap / 2;
    for (var i = 0; i * step <= top + 1e-9; i++) {
      var x = labelW + i * step * scale;
      ctx.strokeStyle = css.line; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x + 0.5, topPad - 4); ctx.lineTo(x + 0.5, axisY + 5); ctx.stroke();
      ctx.fillStyle = css.muted; ctx.textAlign = "center"; ctx.font = "12px system-ui, sans-serif";
      ctx.fillText((i * step).toFixed(digits) + " m", x, axisY + 20);
    }
    lines.forEach(function (l, gi) {
      var y0 = topPad + gi * groupH;
      ctx.fillStyle = css.ink; ctx.textAlign = "right"; ctx.font = (l.mine ? "" : "600 ") + "12.5px system-ui, sans-serif";
      var label = l.name;
      while (label.length > 4 && ctx.measureText(label).width > labelW - 14) { label = clip(label, label.length - 1); }
      ctx.fillText(label, labelW - 10, y0 + (groupH - groupGap) / 2 + 4);
      keys.forEach(function (k, ki) {
        var v = l.v[k + "_m"], y = y0 + ki * (barH + gap), binds = l.v.binding === k;
        ctx.fillStyle = cols[k];
        ctx.fillRect(labelW, y, Math.max(1, v * scale), barH);
        if (binds) { ctx.strokeStyle = css.ink; ctx.lineWidth = 2; ctx.strokeRect(labelW + 1, y + 1, Math.max(1, v * scale) - 2, barH - 2); }
        ctx.fillStyle = css.ink; ctx.textAlign = "left";
        ctx.font = (binds ? "700 " : "") + "11.5px ui-monospace, Menlo, monospace";
        ctx.fillText(v.toFixed(2) + " m" + (binds ? "  leap (" + info.limit_labels[k] + ")" : ""), labelW + v * scale + 6, y + barH - 1);
      });
    });
    ctx.strokeStyle = css.strong; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(labelW, topPad - 4); ctx.lineTo(labelW, axisY + 5); ctx.stroke();
    if (all.length > lines.length) {
      $("sm-mass-note").textContent += " The chart shows the first " + lines.length + " of " + all.length + " animals; the table has all of them.";
    }
  }

  function renderReference(ref, notes) {
    var a = ref.animal;
    var mine = userRow();
    renderHeadline();
    renderSameMuscle();
    $("sim-sub").textContent = "The lemur is one measured " + a.common_name + " (" + a.name + ", leg " +
      fmt(a.L_m * 1000, 0) + " mm, " + a.mass_kg + " kg)" +
      (mine ? ". Your animal, " + clip(mine.name, 40) + ", has the plain brown coat." : ". Add your own animal below to see it leap beside the lemur.");
    renderTiles();

    var pub = ref.published_range;
    var fl = ref.models.force_limited.max_range_m;
    $("published").textContent = "Published lab running jumps (" + pub.refers_to.replace("FLAG: ", "") + "): " +
      pub.min_m + " to " + pub.max_m + " m, task distances in a lab setup, not maximum leaps. The force-limited leap of the reference lemur, " +
      fmt(fl, 2) + " m, is " + (ref.within_published_range ? "inside" : "outside") + " that range.";

    var tl = state.scene.timelines.models, tc = state.scene.timelines.closeup_reference;
    var explain = $("explain");
    clear(explain);
    [
      "The animal with the ringed tail is ONE measured " + a.common_name + " (" + a.name + "), not an average lemur.",
      "Each leap has two parts. Push-off: the toe stays planted while the hip moves along a straight line. Flight: a drag-free arc. " +
        "The tag at the top left of the picture always says how much the part on screen is slowed. Close-up: push-off " +
        fmt(tc.pushoff_slowdown, 1) + " times, flight " + fmt(tc.flight_slowdown, 0) + " times. All models: " +
        fmt(tl.pushoff_slowdown, 1) + " times until the last animal has taken off, then real time. The player speed slows everything further.",
      "Distances are measured at the hip: from where the hip is at take-off to where it is at landing. The feet and hands touch down ahead of that mark.",
      "Close-up shows the estimated maximum leap (the central value). The faint band on the ground runs from the low to the high estimate of the landing point. It is an estimate, not a measurement.",
      "All models adds the earlier hypotheses: the force-limited leap (a push of " + fmt(ref.force.k, 0) + " body weights, a force seen in ordinary lab jumps, not a maximum) and Models A and B, which push with the project's bushbaby calibration (" + fmt(ref.models.A.k, 1) +
        " body weights for Model A). That force is not believable, so those leaps are too long.",
      "The model is only the hip path, the planted toe, the three leg lengths and the distances. The body shape, arms, head, tail and the settle after landing are illustration.",
      "The bar under the ground marks published lab jumps (" + pub.refers_to.replace("FLAG: ", "") + "; " + pub.min_m + " to " + pub.max_m + " m): task distances in a lab setup, not maximum leaps."
    ].forEach(function (text) { explain.appendChild(el("li", { text: text })); });

    var list = $("notes");
    clear(list);
    notes.forEach(function (n) { list.appendChild(el("li", { text: n })); });

    var src = $("source");
    clear(src);
    var quote = el("p", { text: "Force limit, read from " + ref.force.file + " (" + ref.force.column + " column): " });
    quote.appendChild(el("q", { text: ref.force.quote }));
    src.appendChild(quote);
    src.appendChild(el("p", { text: "Source: " + ref.force.source + ". " + ref.force.url }));
    src.appendChild(el("p", { text: "It covers " + ref.force.refers_to.replace("FLAG: ", "") + ". Leg lengths and mass of the reference lemur: " + a.file + "." }));
  }

  function renderRecFiles() {
    var box = $("rec-files");
    clear(box);
    if (!state.meta) { return; }
    var kinds = state.meta.video || [];
    var isDefault = Math.abs(parseFloat(currentC()) - state.meta.limits.c_default) < 1e-9;
    var kind = (isDefault && kinds.indexOf("mp4") >= 0) ? "MP4" : "GIF";
    box.appendChild(el("span", { text: "Rendered by Python instead: " }));
    box.appendChild(el("a", { text: "video of the lemur (" + kind + ")",
      attrs: { href: "/api/video?c=" + encodeURIComponent(currentC()), download: "" } }));
    if (state.scene && state.scene.user_row !== null && state.source) {
      box.appendChild(el("span", { text: " or " }));
      var b = el("button", { cls: "link", text: "a GIF with your animal (takes a few seconds)", attrs: { type: "button" } });
      b.addEventListener("click", function () { downloadRowGif(b); });
      box.appendChild(b);
    }
  }

  function downloadRowGif(button) {
    if (!state.source) { return; }
    button.disabled = true;
    $("rec-status").textContent = "Python is drawing the GIF…";
    requestFor("/api/video").then(function (resp) {
      if (resp.status === 429) { throw new Error("busy"); }
      if (!resp.ok) { throw new Error("refused"); }
      return resp.blob();
    }).then(function (blob) {
      saveBlob(blob, "leap_with_my_animal.gif");
      $("rec-status").textContent = "The GIF was downloaded.";
    }).catch(function (err) {
      $("rec-status").textContent = (err && err.message === "busy")
        ? "Python is still drawing another video. Try again in a few seconds." : "The GIF could not be made.";
    }).then(function () { button.disabled = false; });
  }

  // ---------- the scene ----------
  // One prepared actor: the pack, its shapes with their offset into the flat point list, the
  // shapes grouped by layer, the box that holds every key pose, and a buffer for the pose shown.
  // Unpacking only (leapsim.lemur.encode_pack): each key pose is a base64 text of zigzag varints;
  // key 0 holds its integers, every later key the differences from the key before.
  function decodeKeys(pack) {
    if (pack.q) { return pack.q; }
    var out = [], prev = null;
    pack.q64.forEach(function (text) {
      var bin = window.atob(text), row = [], z = 0, shift = 0;
      for (var i = 0; i < bin.length; i++) {
        var b = bin.charCodeAt(i);
        z |= (b & 0x7f) << shift;
        if (b & 0x80) { shift += 7; } else { row.push((z & 1) ? -((z + 1) >> 1) : (z >> 1)); z = 0; shift = 0; }
      }
      var arr = new Int32Array(row.length);
      for (var k = 0; k < row.length; k++) { arr[k] = prev ? prev[k] + row[k] : row[k]; }
      out.push(arr);
      prev = arr;
    });
    return out;
  }

  function prepare(a) {
    var pack = a.drawing.pack, offset = 0, byLayer = {};
    pack.q = decodeKeys(pack);
    var shapes = pack.template.map(function (t) {
      var s = { id: t.id, layer: t.layer, stroke: t.stroke, fill: t.fill, n: t.n, alpha: t.alpha, start: offset };
      offset += 2 * t.n;
      (byLayer[t.layer] = byLayer[t.layer] || []).push(s);
      return s;
    });
    var layers = Object.keys(byLayer).map(Number).sort(function (p, q) { return p - q; }).map(function (k) {
      return { layer: k, shapes: byLayer[k], stroked: byLayer[k].filter(function (s) { return s.stroke; }) };
    });
    var x0 = Infinity, x1 = -Infinity, y1 = -Infinity, u = pack.unit_m;
    pack.q.forEach(function (q, i) {
      var hx = pack.hip[i][0], hy = pack.hip[i][1];
      for (var j = 0; j < q.length; j += 2) {
        var x = hx + q[j] * u, y = hy + q[j + 1] * u;
        if (x < x0) { x0 = x; }
        if (x > x1) { x1 = x; }
        if (y > y1) { y1 = y; }
      }
    });
    return { a: a, pack: pack, shapes: shapes, layers: layers, buf: new Float32Array(offset), at: [0, 0],
      box: { x0: x0, x1: x1, y1: y1 }, top: 0, left: 0, right: 0 };
  }

  function keyAt(times, T) {            // the last key with t <= T
    var lo = 0, hi = times.length - 1;
    if (T >= times[hi]) { return hi; }
    while (hi - lo > 1) {
      var mid = (lo + hi) >> 1;
      if (times[mid] <= T) { lo = mid; } else { hi = mid; }
    }
    return lo;
  }

  // The pose at time T, in metres: key pose i, blended in a straight line toward key pose i + 1
  // (point k of a shape toward point k of the same shape). Take-off and landing are key poses,
  // so a blend never crosses them, and the keys are close enough together (Python decides, see
  // lemur.key_times) that the blend is within a small tested distance of the exact pose.
  function poseInto(P, T) {
    var pack = P.pack, t = pack.t, i = keyAt(t, T), j = Math.min(i + 1, t.length - 1);
    var span = t[j] - t[i], w = span > 0 ? clamp((T - t[i]) / span, 0, 1) : 0;
    var u = pack.unit_m, qa = pack.q[i], qb = pack.q[j], ha = pack.hip[i], hb = pack.hip[j], buf = P.buf;
    var hx = ha[0] + (hb[0] - ha[0]) * w, hy = ha[1] + (hb[1] - ha[1]) * w;
    for (var k = 0; k < qa.length; k += 2) {
      buf[k] = hx + (qa[k] + (qb[k] - qa[k]) * w) * u;
      buf[k + 1] = hy + (qa[k + 1] + (qb[k + 1] - qa[k + 1]) * w) * u;
    }
    P.at[0] = hx; P.at[1] = hy;
  }

  function hasUser() { return !!state.scene && state.scene.user_row !== null; }

  // The clip timeline of the view on screen (simvideo.view_timelines): the three-models view
  // runs every animal on one clock with the flight in real time; the close-up and the versus
  // view end when their own animals have settled and show the flight slowed down.
  function timeline() {
    var all = state.scene.timelines, name = "models";
    if (state.view === "versus" && hasUser()) { name = "versus"; }
    else if (state.view === "closeup") { name = (state.focus === "user" && hasUser()) ? "closeup_user" : "closeup_reference"; }
    return all[name] || all.models;
  }

  // Simulation time at clip position s: looked up in the table of times the server sent
  // (simvideo.clip_time at evenly spaced positions).
  function simTime(s) {
    var times = timeline().times, n = times.length - 1, x = clamp(s, 0, 1) * n, i = Math.min(n - 1, Math.floor(x));
    return times[i] + (times[i + 1] - times[i]) * (x - i);
  }

  function setScene(scene, autoplay) {
    var hadUser = hasUser(), previousRow = state.scene ? state.scene.user_row : null;
    state.scene = scene;
    state.actors = scene.actors.map(prepare);
    var user = hasUser();
    document.querySelector('input[name="view"][value="versus"]').disabled = !user;
    if (!user) {
      state.focus = "reference";
      if (state.view === "versus") { state.view = "closeup"; }
    } else if (!hadUser || previousRow !== scene.user_row) {
      state.view = "versus";            // a new animal: show it beside the lemur
    }
    checkRadio("view", state.view);
    checkRadio("focus", state.focus);
    renderRecFiles();
    describeCanvas();
    if (autoplay) {
      state.clip = 0; layoutAndDraw(); play();
    } else {
      pause();
      state.clip = 1;                   // still picture: every animal has landed
      layoutAndDraw();
    }
  }

  function describeCanvas() {
    var parts = state.scene.actors.map(function (a) {
      return (a.who === "user" ? a.name + ", " : "reference lemur, ") + a.label + ": the hip travels " + a.range_m.toFixed(2) + " m";
    });
    $("leap").setAttribute("aria-label", "Animation of the leap, side view. " + parts.join("; ") +
      ". The same numbers are in the summary below and in the results table.");
  }

  function setView(view) {
    if (VIEWS.indexOf(view) < 0 || (view === "versus" && !hasUser())) { view = "closeup"; }
    state.view = view;
    checkRadio("view", view);
    layoutAndDraw();
  }

  // ---------- layout ----------
  var PAD = 14, HUD_H = 40, TITLE_H = 28, TICK_H = 22, BAND_H = 30, CHIP_H = 22, STRIP_PAD = 10;
  var layout = null;

  function lanes() {
    var out = [], view = state.view;
    function pick(who, models) {
      var list = [];
      models.forEach(function (key) {
        state.actors.forEach(function (P) { if (P.a.who === who && P.a.model === key) { list.push(P); } });
      });
      return list;
    }
    // an animal's main leap: its maximum estimate, or the force-limited leap when it has no estimate
    // (Python decides: actor.main)
    function main(who) { return state.actors.filter(function (P) { return P.a.who === who && P.a.main; }); }
    function what(list) {
      return list[0].a.model === MAX ? "estimated maximum leap" : "force-limited leap (no maximum estimate for this animal)";
    }
    var refName = state.reference.animal.common_name + " " + state.reference.animal.name;
    if (view === "versus" && hasUser()) {
      // one lane each, stacked, on one scale, one zero and one clock: neither animal hides the other
      var yours = main("user"), lemur = main("reference");
      out.push({ kind: "versus", actors: yours, hasRef: false, titleShort: "Your animal: " + what(yours),
        title: "Your animal (" + clip(yours[0].a.name, 40) + "): " + what(yours) });
      out.push({ kind: "versus", actors: lemur, hasRef: true, titleShort: "Reference lemur: same scale, same clock",
        title: "Reference lemur (" + refName + "): " + what(lemur) + ", same scale and same clock" });
    } else if (view === "models") {
      var shown = DRAW_ORDER.filter(function (k) { return state.visible[k]; });
      out.push({ kind: "models", actors: pick("reference", shown), hasRef: true, titleShort: "Reference lemur: all models",
        title: "Reference lemur (" + refName + "): the maximum estimate and the earlier hypotheses" });
      if (hasUser()) {
        var mine = pick("user", shown);
        out.push({ kind: "models", actors: mine, hasRef: false, titleShort: "Your animal, same scale", title: "Your animal (" + clip(mine[0].a.name, 40) + "), same scale" });
      }
    } else {
      var who = (state.focus === "user" && hasUser()) ? "user" : "reference";
      var one = main(who);
      out.push({ kind: "closeup", actors: one, hasRef: who === "reference",
        titleShort: who === "reference" ? "Close-up: the reference lemur" : "Close-up: your animal",
        title: who === "reference" ? "Close-up: " + what(one) + " of the reference lemur (" + refName + ")"
          : "Close-up: " + what(one) + " of " + clip(one[0].a.name, 40) });
    }
    out.forEach(function (l) {
      var x0 = Infinity, x1 = -Infinity, y1 = 0, Lmax = 0;
      l.actors.forEach(function (P) {
        x0 = Math.min(x0, P.box.x0); x1 = Math.max(x1, P.box.x1); y1 = Math.max(y1, P.box.y1);
        Lmax = Math.max(Lmax, P.a.L_m);
      });
      var pad = (l.kind === "closeup" ? 0.25 : 0.5) * Lmax;
      // the low-high band of the maximum estimate must fit on the ground of the lane
      l.actors.forEach(function (P) { if (P.a.band) { x1 = Math.max(x1, P.a.band.high_m); } });
      l.x0 = x0 - pad; l.x1 = x1 + pad; l.y1 = y1;
      l.head = l.actors.length > 1 ? 21 * l.actors.length + 14 : 12;     // pixels kept free above the animals for name tags
    });
    return out;
  }

  function chipText(lane, a) {
    var d = a.range_m.toFixed(2) + " m";
    // the mark is the model point: the hip. Feet and hands touch down ahead of it.
    if (lane.kind === "closeup" || lane.kind === "versus") { return "hip travelled " + d; }
    return shortLabel(a.model) + " " + d;
  }

  function layoutAndDraw() {
    if (!state.scene || !state.reference) { return; }
    var canvas = $("leap"), ctx = canvas.getContext("2d");
    var width = Math.max(320, $("stage").clientWidth);
    var ls = lanes();
    var maxSky = ls.length > 1 ? 235 : (state.view === "models" ? 350 : 330);
    ls.forEach(function (l) { l.scale = Math.min(width / (l.x1 - l.x0), (maxSky - l.head) / l.y1); });
    var scale = Math.min.apply(null, ls.map(function (l) { return l.scale; }));
    var left = Math.min.apply(null, ls.map(function (l) { return l.x0; }));
    var y = HUD_H;
    ctx.font = "600 12px system-ui, sans-serif";
    ls.forEach(function (l) {
      l.scale = scale; l.x0 = left; l.x1 = left + width / scale;       // lanes share one scale and one zero
      l.sky = Math.max(ls.length > 1 ? 90 : 110, l.y1 * scale + l.head);
      // landing labels: rows in the ground strip, so that labels never overlap
      var rows = [], chips = [];
      l.actors.slice().sort(function (p, q) { return p.a.range_m - q.a.range_m; }).forEach(function (P) {
        var text = chipText(l, P.a), w = ctx.measureText(text).width + 30;
        var cx = (P.a.range_m - l.x0) * scale;
        var x = clamp(cx - w / 2, 6, width - w - 6), row = 0;
        while (rows[row] !== undefined && x < rows[row] + 8) { row++; }
        rows[row] = x + w;
        chips.push({ P: P, text: text, x: x, w: w, row: row, cx: cx });
      });
      l.chips = chips;
      l.rows = rows.length;
      l.top = y;
      l.ground = y + TITLE_H + l.sky;
      l.strip = TICK_H + (l.hasRef ? BAND_H : 0) + rows.length * CHIP_H + STRIP_PAD;
      y = l.ground + l.strip;
    });
    var height = Math.ceil(y);
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    canvas.style.height = height + "px";
    layout = { lanes: ls, width: width, height: height, dpr: dpr };
    $("legend").hidden = state.view !== "models";
    $("focus").hidden = !(state.view === "closeup" && hasUser());
    renderDrawingNote(ls);
    draw();
  }

  // Notes about the drawing, written by Python (lemur notes). The first animal's notes are shown
  // in full; a second animal gets Python's short form of the same sentences.
  function renderDrawingNote(ls) {
    var parts = [], done = [], reasonGiven = false;
    ls.forEach(function (l) {
      l.actors.forEach(function (P) {
        var who = P.a.who === "user" ? clip(P.a.name, 30) : "Reference lemur";
        if (!P.a.main || done.indexOf(who) >= 0) { return; }
        // the short form says "(same reason)": only after an animal whose full notes gave the reason
        var notes = (reasonGiven ? P.a.notes_short : P.a.notes) || [];
        if (!notes.length) { return; }
        done.push(who);
        // an anatomical leg whose first note has a short form: that note is the one with the reason
        if (P.a.tier === "anatomical" && P.a.notes_short && P.a.notes[0] !== P.a.notes_short[0]) { reasonGiven = true; }
        // one animal on screen needs no name; with two, each animal's notes start with its name
        parts.push({ who: who, text: notes.join(" ") });
      });
    });
    $("drawing-note").textContent = parts.map(function (p) {
      return (parts.length > 1 ? p.who + ": " : "") + p.text;
    }).join(" ");
  }

  // The first title that fits the width; if none does, the last one cut at a word with "...".
  function fitTitle(ctx, titles, maxW) {
    var list = titles.filter(function (t) { return !!t; });
    for (var i = 0; i < list.length; i++) { if (ctx.measureText(list[i]).width <= maxW) { return list[i]; } }
    var words = list[list.length - 1].split(" ");
    while (words.length > 1 && ctx.measureText(words.join(" ") + " ...").width > maxW) { words.pop(); }
    return words.join(" ") + " ...";
  }

  function niceStep(scale) {
    var steps = [0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50];
    for (var i = 0; i < steps.length; i++) { if (steps[i] * scale >= 64) { return steps[i]; } }
    return 100;
  }

  // ---------- painting ----------
  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function trace(ctx, lane, buf, s) {
    var sc = lane.scale, ox = -lane.x0 * sc, gy = lane.ground, k = s.start, end = s.start + 2 * s.n;
    ctx.moveTo(ox + buf[k] * sc, gy - buf[k + 1] * sc);
    for (k += 2; k < end; k += 2) { ctx.lineTo(ox + buf[k] * sc, gy - buf[k + 1] * sc); }
    ctx.closePath();
  }

  // The painter rule of leapsim.lemur (the GIF and the MP4 use the same): layers in ascending
  // order; in each layer first stroke every shape marked "stroke" in the outline colour with
  // round joins, then fill every shape in the colour of its role.
  function paintActor(ctx, lane, P) {
    var pal = P.a.drawing.palette[state.theme], scene = state.scene;
    var lw = clamp(scene.line_per_L * P.a.L_m * lane.scale, scene.line_px_range[0], scene.line_px_range[1]);
    var x0 = Infinity, x1 = -Infinity, top = Infinity, bottom = -Infinity, buf = P.buf, sc = lane.scale;
    P.layers.forEach(function (layer) {
      if (layer.stroked.length) {
        ctx.beginPath();
        layer.stroked.forEach(function (s) { trace(ctx, lane, buf, s); });
        ctx.lineJoin = "round"; ctx.lineWidth = lw; ctx.strokeStyle = pal.outline; ctx.setLineDash([]);
        ctx.stroke();
      }
      layer.shapes.forEach(function (s) {
        ctx.beginPath();
        trace(ctx, lane, buf, s);
        ctx.globalAlpha = s.alpha === undefined ? 1 : s.alpha;
        ctx.fillStyle = pal[s.fill];
        ctx.fill();
        ctx.globalAlpha = 1;
        if (layer.layer >= 0) {
          for (var k = s.start; k < s.start + 2 * s.n; k += 2) {
            if (buf[k] < x0) { x0 = buf[k]; }
            if (buf[k] > x1) { x1 = buf[k]; }
            if (lane.ground - buf[k + 1] * sc < top) { top = lane.ground - buf[k + 1] * sc; }
            if (lane.ground - buf[k + 1] * sc > bottom) { bottom = lane.ground - buf[k + 1] * sc; }
          }
        }
      });
    });
    P.top = top; P.bottom = bottom; P.left = (x0 - lane.x0) * sc; P.right = (x1 - lane.x0) * sc;
  }

  // Name tags of one lane. Two models share one tag joined by "=" only when Python says they
  // give this animal exactly the same leap (actor.same_leap, see simvideo.build_scene). Animals
  // that merely stand on the same spot, as all three do before push-off, keep a tag each.
  function tagGroups(actors, label) {
    var groups = [];
    actors.forEach(function (P) {
      var g = null;
      groups.forEach(function (h) {
        if (h.P.a.who === P.a.who && (h.P.a.same_leap || []).indexOf(P.a.model) >= 0) { g = h; }
      });
      if (g) { g.text += " = " + label(P.a.model); } else { groups.push({ P: P, text: label(P.a.model) }); }
    });
    return groups;
  }

  function chip(ctx, x, y, w, text, dot) {
    ctx.fillStyle = state.css.surface; ctx.globalAlpha = 0.92;
    roundRect(ctx, x, y, w, 18, 5); ctx.fill();
    ctx.globalAlpha = 1;
    ctx.fillStyle = dot;
    roundRect(ctx, x + 6, y + 5, 8, 8, 2); ctx.fill();
    ctx.fillStyle = state.css.ink; ctx.font = "600 12px system-ui, sans-serif"; ctx.textAlign = "left";
    ctx.fillText(text, x + 20, y + 13);
  }

  function draw() {
    if (!layout || !state.scene) { return; }
    var canvas = $("leap"), ctx = canvas.getContext("2d");
    var scene = state.scene, tl = timeline(), now = simTime(state.clip);
    var pal = scene.actors[0].drawing.palette[state.theme], css = state.css, W = layout.width;
    ctx.setTransform(layout.dpr, 0, 0, layout.dpr, 0, 0);
    ctx.globalAlpha = 1; ctx.setLineDash([]);
    ctx.fillStyle = pal.sky;
    ctx.fillRect(0, 0, W, layout.height);
    ctx.textBaseline = "alphabetic";

    layout.lanes.forEach(function (lane) {
      var s = lane.scale, X = function (x) { return (x - lane.x0) * s; }, gy = lane.ground;
      // ground strip, ground line, distance marks (metres from where the hip is at take-off)
      ctx.fillStyle = pal.ground;
      ctx.fillRect(0, gy, W, lane.strip);
      ctx.strokeStyle = pal.ground_line; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W, gy); ctx.stroke();
      var step = niceStep(s), digits = step < 0.1 ? 2 : (step < 1 ? 1 : 0);
      ctx.font = "12px system-ui, sans-serif"; ctx.fillStyle = css.ink; ctx.textAlign = "center"; ctx.lineWidth = 1.5;
      // the zero label is the long one ("hip at take-off"): it is drawn first, and a neighbour
      // that would touch it is left out (its tick mark stays)
      var zeroText = "0 (hip at take-off)", zeroHalf = ctx.measureText(zeroText).width / 2, zx = X(0);
      var zeroShown = zx - zeroHalf > 4 && zx + zeroHalf < W - 4;
      if (zeroShown) { ctx.fillText(zeroText, zx, gy + 19); }
      for (var k = Math.ceil(lane.x0 / step); k * step <= lane.x1; k++) {
        var x = X(k * step);
        ctx.beginPath(); ctx.moveTo(x, gy); ctx.lineTo(x, gy + 6); ctx.stroke();
        if (k === 0 && zeroShown) { continue; }
        var label = k === 0 ? "0" : (k * step).toFixed(digits) + " m", half = ctx.measureText(label).width / 2;
        if (x > (k === 0 ? 8 : 26) && x < W - 26 && !(zeroShown && Math.abs(x - zx) < half + zeroHalf + 8)) {
          ctx.fillText(label, x, gy + 19);
        }
      }
      ctx.fillStyle = css.ink; ctx.font = "600 13px system-ui, sans-serif"; ctx.textAlign = "left";
      ctx.fillText(fitTitle(ctx, [lane.title, lane.titleShort], W - 2 * PAD), PAD, lane.top + 19);

      // published lab distances: a bar in the ground strip
      if (lane.hasRef) {
        var pub = state.reference.published_range;
        var bx0 = clamp(X(pub.min_m), 0, W), bx1 = clamp(X(pub.max_m), 0, W), by = gy + TICK_H + lane.rows * CHIP_H + 6;
        var species = pub.refers_to.replace("FLAG: ", "");
        var note = "published lab running jumps, " + pub.min_m + " to " + pub.max_m + " m (" + species + "; lab task distances, not maximum leaps)";
        ctx.font = "12px system-ui, sans-serif";
        var noteW = ctx.measureText(note).width;
        if (noteW > W - 2 * PAD) { note = "published lab running jumps of lemurs, " + pub.min_m + " to " + pub.max_m + " m (not maximum leaps)"; noteW = ctx.measureText(note).width; }
        if (noteW > W - 2 * PAD) { note = "published lemur lab jumps, " + pub.min_m + " to " + pub.max_m + " m (not maxima)"; noteW = ctx.measureText(note).width; }
        if (bx1 > bx0) {
          ctx.fillStyle = css.ink; ctx.globalAlpha = 0.72;
          ctx.fillRect(bx0, by, bx1 - bx0, 5);
          if (X(pub.min_m) >= 0) { ctx.fillRect(bx0, by - 3, 2, 11); }
          if (X(pub.max_m) <= W) { ctx.fillRect(bx1 - 2, by - 3, 2, 11); }
          ctx.globalAlpha = 1;
        }
        ctx.fillStyle = css.ink; ctx.textAlign = "left";
        ctx.fillText(note, clamp(bx0, PAD, Math.max(PAD, W - noteW - PAD)), by + 20);
      }

      // the maximum estimate's range: a faint band on the ground from the low to the high landing
      // point (both numbers from Python), with a tick and a label at each end
      lane.actors.forEach(function (P) {
        var band = P.a.band;
        if (!band) { return; }
        var b0 = clamp(X(band.low_m), 0, W), b1 = clamp(X(band.high_m), 0, W), col = colour(P.a.model);
        ctx.fillStyle = col; ctx.globalAlpha = 0.28;
        ctx.fillRect(b0, gy - 7, b1 - b0, 14);
        ctx.globalAlpha = 0.9;
        ctx.fillRect(b0, gy - 12, 2, 19); ctx.fillRect(b1 - 2, gy - 12, 2, 19);
        ctx.globalAlpha = 1;
        ctx.fillStyle = css.ink; ctx.font = "600 11px system-ui, sans-serif";
        ctx.textAlign = "left"; ctx.fillText("low " + band.low_m.toFixed(2) + " m", b0 + 5, gy - 14);
        ctx.textAlign = "right"; ctx.fillText("high " + band.high_m.toFixed(2) + " m", b1 - 5, gy - 14);
        ctx.textAlign = "left";
      });

      // a leap shown as a landing mark only (the force-limited leap beside a maximum estimate):
      // an open triangle on the ground with its distance, both from Python
      if (lane.kind === "models") {
        lane.actors.forEach(function (P) {
          (P.a.marks || []).forEach(function (mark) {
            if (!state.visible[mark.model]) { return; }
            var mx = X(mark.range_m), col = colour(mark.model);
            ctx.strokeStyle = col; ctx.lineWidth = 2;
            ctx.beginPath(); ctx.moveTo(mx - 6, gy - 11); ctx.lineTo(mx + 6, gy - 11); ctx.lineTo(mx, gy - 1); ctx.closePath(); ctx.stroke();
            // its words go under the lane title, with the same open triangle, clear of every tag
            var ty = lane.top + 38;
            ctx.beginPath(); ctx.moveTo(PAD, ty - 9); ctx.lineTo(PAD + 10, ty - 9); ctx.lineTo(PAD + 5, ty); ctx.closePath(); ctx.stroke();
            ctx.fillStyle = css.ink; ctx.font = "12px system-ui, sans-serif"; ctx.textAlign = "left";
            ctx.fillText(mark.label + ": lands at " + mark.range_m.toFixed(2) + " m (open mark on the ground, no animal drawn)", PAD + 16, ty);
          });
        });
      }

      // the hip path so far (the model point), then the animals
      lane.actors.forEach(function (P) {
        var T = Math.min(now, P.a.end_s);
        poseInto(P, T);
        var t = P.pack.t, hip = P.pack.hip, stop = Math.min(T, P.a.landing_s);
        ctx.beginPath();
        ctx.moveTo(X(hip[0][0]), gy - hip[0][1] * s);
        for (var i = 1; i < t.length && t[i] <= stop; i++) { ctx.lineTo(X(hip[i][0]), gy - hip[i][1] * s); }
        if (T <= P.a.landing_s) { ctx.lineTo(X(P.at[0]), gy - P.at[1] * s); }
        ctx.strokeStyle = colour(P.a.model); ctx.lineWidth = 2; ctx.globalAlpha = 0.8;
        ctx.setLineDash([6, 4]);
        ctx.stroke();
        ctx.setLineDash([]); ctx.globalAlpha = 1;
      });
      lane.actors.forEach(function (P) { paintActor(ctx, lane, P); });

      // name tags above the animals (not needed when the lane holds one animal)
      if (lane.actors.length > 1) {
        ctx.font = "600 12px system-ui, sans-serif";
        var placed = [];
        tagGroups(lane.actors.slice().reverse(), shortLabel).forEach(function (g) {
          var P = g.P, text = g.text;
          var w = ctx.measureText(text).width + 28;
          var x = clamp((P.left + P.right) / 2 - w / 2, 4, W - w - 4);
          var y = P.top - 26, moved = true;
          while (moved) {                 // a tag that would cover another tag or another animal moves up
            moved = false;
            for (var i = 0; i < placed.length; i++) {
              var q = placed[i];
              if (x < q.x + q.w + 4 && q.x < x + w + 4 && y < q.y + 21 && q.y < y + 21) { y = q.y - 21; moved = true; }
            }
            for (var j = 0; j < lane.actors.length; j++) {
              var Q = lane.actors[j];
              if (x < Q.right + 4 && Q.left < x + w + 4 && y + 18 > Q.top - 6 && y < Q.bottom) { y = Q.top - 26; moved = true; }
            }
          }
          y = Math.max(lane.top + TITLE_H - 4, y);
          placed.push({ x: x, y: y, w: w });
          chip(ctx, x, y, w, text, colour(P.a.model));
        });
      }

      // landing marks appear when each leap has landed
      lane.chips.forEach(function (c) {
        var a = c.P.a;
        if (now < a.landing_s - 1e-4) { return; }
        var y = gy + TICK_H + c.row * CHIP_H, col = colour(a.model);
        ctx.strokeStyle = col; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(c.cx, gy); ctx.lineTo(c.cx, gy + 7); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(c.cx, gy - 1); ctx.lineTo(c.cx - 6, gy - 11); ctx.lineTo(c.cx + 6, gy - 11); ctx.closePath();
        ctx.fillStyle = col; ctx.fill();
        ctx.strokeStyle = css.surface; ctx.lineWidth = 1; ctx.stroke();
        chip(ctx, c.x, y, c.w, c.text, col);
      });
    });

    // top band: what part of the leap this is, how it is slowed, and the clock
    var push = now < tl.t_push_max_s - 1e-9;
    var landed = layout.lanes.some(function (l) {
      return l.actors.some(function (P) { return P.a.settle_note && now > P.a.landing_s + 1e-9; });
    });
    // one animal on screen: name the part of the leap. Several: they take off at different
    // moments, so the tag says only how the clock runs.
    var single = layout.lanes.length === 1 && layout.lanes[0].actors.length === 1;
    var slowPush = tl.pushoff_slowdown >= 1.05 ? "slow motion ×" + tl.pushoff_slowdown.toFixed(1) : "real time";
    var slowFly = tl.flight_slowdown >= 1.05 ? "slow motion ×" + tl.flight_slowdown.toFixed(0) : "real time";
    var tag = single ? (push ? "PUSH-OFF  ·  " + slowPush : "FLIGHT AND LANDING  ·  " + slowFly)
      : (push ? slowPush.toUpperCase() + " until the last take-off" : slowFly.toUpperCase());
    ctx.font = "600 12px system-ui, sans-serif"; ctx.textAlign = "left";
    var tw = ctx.measureText(tag).width + 20;
    ctx.fillStyle = css.ink;
    roundRect(ctx, PAD, 9, tw, 23, 6); ctx.fill();
    ctx.fillStyle = pal.sky;
    ctx.fillText(tag, PAD + 10, 25);
    ctx.font = "600 14px ui-monospace, Menlo, monospace"; ctx.textAlign = "right"; ctx.fillStyle = css.ink;
    var clock = "t = " + now.toFixed(3) + " s";
    ctx.fillText(clock, W - PAD, 26);
    var clockW = ctx.measureText(clock).width;
    ctx.font = "12px system-ui, sans-serif"; ctx.fillStyle = css.muted; ctx.textAlign = "left";
    var extra = (state.speed === 1 ? "" : "player speed " + state.speed + "x") +
      (landed ? (state.speed === 1 ? "" : "  ·  ") + scene.settle_note : "");
    if (extra && PAD + tw + 12 + ctx.measureText(extra).width < W - PAD - clockW - 12) {
      ctx.fillText(extra, PAD + tw + 12, 25);
    } else if (state.speed !== 1 && PAD + tw + 12 + ctx.measureText("player speed " + state.speed + "x").width < W - PAD - clockW - 12) {
      ctx.fillText("player speed " + state.speed + "x", PAD + tw + 12, 25);
    }

    $("clock").textContent = clock;
    $("scrub").value = String(Math.round(state.clip * SCRUB_MAX));
    $("scrub").setAttribute("aria-valuetext", now.toFixed(3) + " seconds, " + (push ? "push-off" : "flight and landing"));
  }

  // ---------- playback ----------
  function tick(ts) {
    if (!state.playing) { return; }
    var dt = state.lastTick === null ? 0 : Math.min(0.1, (ts - state.lastTick) / 1000);
    state.lastTick = ts;
    if (state.clip >= 1) {
      state.held += dt;
      if (state.held >= (state.recorder ? HOLD_S : 0)) { pause(); draw(); stopRecording(); return; }
    } else {
      state.clip = Math.min(1, state.clip + dt * state.speed / timeline().duration_s);
    }
    draw();
    window.requestAnimationFrame(tick);
  }
  function play() {
    if (!state.scene) { return; }
    if (state.clip >= 1) { state.clip = 0; }
    state.held = 0; state.lastTick = null;
    if (!state.playing) { state.playing = true; window.requestAnimationFrame(tick); }
    $("play").textContent = "Pause";
  }
  function pause() {
    state.playing = false;
    $("play").textContent = "Play";
  }
  function seek(s) {
    if (!state.scene) { return; }
    pause();
    state.clip = clamp(s, 0, 1);
    draw();
  }
  function stepFrames(n) {             // one frame of the 30 per second clip
    if (!state.scene) { return; }
    seek(state.clip + n / (timeline().n_frames - 1));
  }

  // ---------- recording the canvas (only when the browser can) ----------
  function recordType() {
    if (!window.MediaRecorder || !$("leap").captureStream) { return null; }
    for (var i = 0; i < RECORD_TYPES.length; i++) {
      if (MediaRecorder.isTypeSupported(RECORD_TYPES[i][0])) { return RECORD_TYPES[i]; }
    }
    return null;
  }
  function canRecord() { return params.get("norecord") !== "1" && recordType() !== null; }

  function startRecording() {
    var type = recordType(), chunks = [], recorder;
    try {
      recorder = new MediaRecorder($("leap").captureStream(30), { mimeType: type[0], videoBitsPerSecond: 8000000 });
    } catch (err) {
      $("rec-status").textContent = "This browser refused to record the picture. Use the video rendered by Python instead.";
      return;
    }
    recorder.addEventListener("dataavailable", function (e) { if (e.data && e.data.size) { chunks.push(e.data); } });
    recorder.addEventListener("stop", function () {
      state.recorder = null;
      $("record").textContent = "Record video";
      $("record").classList.remove("recording");
      if (chunks.length) {
        saveBlob(new Blob(chunks, { type: type[0].split(";")[0] }), "leap_" + state.view + "." + type[1]);
        $("rec-status").textContent = "Recorded: the file leap_" + state.view + "." + type[1] + " is in your downloads.";
      } else {
        $("rec-status").textContent = "Nothing was recorded.";
      }
    });
    state.recorder = recorder;
    $("record").textContent = "Stop recording";
    $("record").classList.add("recording");
    $("rec-status").textContent = "Recording this view once from the start, at the chosen speed…";
    state.clip = 0; draw();
    recorder.start();
    play();
  }
  function stopRecording() {
    if (state.recorder && state.recorder.state !== "inactive") { state.recorder.stop(); }
  }
  function setupRecording() {
    if (canRecord()) { return; }
    $("record").setAttribute("aria-disabled", "true");
    $("rec-status").textContent = "This browser cannot record the picture as a video.";
  }

  // ---------- results table and bar chart ----------
  var MODEL_COLS = [
    ["k", "push force", "body weights", 1, "Mean push force along the take-off direction, in multiples of the animal's weight."],
    ["best_angle_deg", "angle", "degrees", 1, "Take-off angle above the ground that gives the longest leap."],
    ["takeoff_speed_ms", "take-off speed", "m/s", 2, "Speed of the hip when the toe leaves the ground."],
    ["max_range_m", "leap", "m", 2, "Horizontal distance from take-off to landing, level ground, no air drag."],
    ["max_vertical_rise_m", "straight up", "m", 2, "How high the hip rises if the same push is aimed straight up."]
  ];
  var BASE_COLS = [
    ["row", "row", "", function (r) { return r.row; }, 0, "Line of this animal in your table."],
    ["name", "name", "", function (r) { return String(r.name).toLowerCase(); }, null, "The name you gave. Shown as text only."],
    ["mass_kg", "mass", "kg", function (r) { return r.mass_kg; }, 3, "Body mass you entered."],
    ["L_m", "leg length L", "mm", function (r) { return r.L_m * 1000; }, 1, "Hip to knee + knee to ankle + ankle to the base of the fourth toe."],
    ["rel", "relative leg", "m per kg^⅓", function (r) { return r.rel_leg_length; }, 3, "Leg length divided by the cube root of body mass: long legs for the body size give a larger number."],
    ["d_m", "push distance d", "m", function (r) { return r.d_m; }, 3, "How far the hip moves while the foot pushes: L × (1 − c)."]
  ];

  // columns of the maximum estimate: [id, heading, unit, value(estimate), digits, help]
  var MAX_COLS = [
    ["central", "max leap", "m", function (e) { return e.range_m.central; }, 2, "Estimated maximum standing leap, central value: an energy budget from published muscle data. An estimate, not a measurement."],
    ["low", "low", "m", function (e) { return e.range_m.low; }, 2, "Low estimate: the lowest published muscle fraction with the lowest published muscle work."],
    ["high", "high", "m", function (e) { return e.range_m.high; }, 2, "High estimate: the highest published muscle fraction with the highest published muscle work."],
    ["rise", "straight up", "m", function (e) { return e.rise_m.central; }, 2, "Central estimate of the rise if the same energy went straight up."]
  ];
  function maxValue(r, c) {
    var e = r.max_estimate;
    return (e && e.status === "ok") ? c[3](e) : null;
  }

  function sortValue(r, col) {
    for (var i = 0; i < BASE_COLS.length; i++) { if (BASE_COLS[i][0] === col) { return BASE_COLS[i][3](r); } }
    var parts = col.split(":");
    if (parts[0] === MAX) {
      for (var j = 0; j < MAX_COLS.length; j++) {
        if (MAX_COLS[j][0] === parts[1]) { var v = maxValue(r, MAX_COLS[j]); return v === null ? -1 : v; }
      }
    }
    return r.models[parts[0]][parts[1]];
  }

  function sortHeader(id, label, unit, help, cls) {
    var th = el("th", { cls: cls || "", attrs: { scope: "col", title: help } });
    var b = el("button", { cls: "sort", text: label, attrs: { type: "button", title: help } });
    b.addEventListener("click", function () {
      state.sort = { col: id, dir: state.sort.col === id ? -state.sort.dir : 1 };
      renderResults();
    });
    th.appendChild(b);
    if (unit) { th.appendChild(el("small", { text: unit })); }
    if (state.sort.col === id) { th.setAttribute("aria-sort", state.sort.dir > 0 ? "ascending" : "descending"); }
    return th;
  }

  function renderResults() {
    var section = $("results"), res = state.result;
    if (!res || !state.meta) { section.hidden = true; return; }
    section.hidden = false;
    $("results-sub").textContent = plural(res.n_rows, "animal") + " at c = " + fmt(res.c, 2) +
      " (assumption). First the estimated maximum leap with its low and high value; then the earlier hypotheses: Models A and B use " + fmt(res.k_anchor, 1) + " body weights from the bushbaby calibration; force-limited uses " +
      fmt(res.k_force_limit, 1) + ". Press Play on a row to watch that animal beside the lemur. Click a column heading to sort; the table scrolls sideways.";

    var table = $("table");
    clear(table);
    var top = el("tr");
    top.appendChild(el("td", { attrs: { colspan: BASE_COLS.length + 1 } }));
    var maxHead = el("th", { cls: "group", attrs: { colspan: MAX_COLS.length, scope: "colgroup" }, text: state.meta.model_labels[MAX] });
    maxHead.style.borderTopColor = colour(MAX);
    top.appendChild(maxHead);
    EARLIER.forEach(function (key) {
      var th = el("th", { cls: "group", attrs: { colspan: MODEL_COLS.length, scope: "colgroup" }, text: state.meta.model_labels[key] });
      th.style.borderTopColor = colour(key);
      top.appendChild(th);
    });
    top.appendChild(el("td"));
    var head = el("tr");
    head.appendChild(el("th", { attrs: { scope: "col" } }, [el("span", { cls: "visually-hidden", text: "watch" })]));
    BASE_COLS.forEach(function (c) { head.appendChild(sortHeader(c[0], c[1], c[2], c[5], c[0] === "name" ? "left" : "")); });
    MAX_COLS.forEach(function (c, j) { head.appendChild(sortHeader(MAX + ":" + c[0], c[1], c[2], c[5], j === 0 ? "group-start" : "")); });
    EARLIER.forEach(function (key) {
      MODEL_COLS.forEach(function (c, j) {
        head.appendChild(sortHeader(key + ":" + c[0], c[1], c[2], c[4], j === 0 ? "group-start" : ""));
      });
    });
    head.appendChild(el("th", { cls: "left", attrs: { scope: "col" }, text: "flags" }));
    table.appendChild(el("thead", {}, [top, head]));

    var help = $("col-help");
    clear(help);
    BASE_COLS.concat(MAX_COLS).concat(MODEL_COLS.map(function (c) { return [c[0], c[1], c[2], null, null, c[4]]; })).forEach(function (c) {
      help.appendChild(el("dt", { text: c[1] + (c[2] ? " (" + c[2] + ")" : "") }));
      help.appendChild(el("dd", { text: c[5] }));
    });
    help.appendChild(el("dt", { text: "flags" }));
    help.appendChild(el("dd", { text: "Warnings for this row, for example a model that needs a force no animal is known to make." }));

    var body = el("tbody");
    var warnings = $("row-warnings");
    clear(warnings);
    var ref = res.reference;
    var sorted = res.rows.slice().sort(function (p, q) {
      var a = sortValue(p, state.sort.col), b = sortValue(q, state.sort.col);
      return (a < b ? -1 : (a > b ? 1 : p.row - q.row)) * state.sort.dir;
    });
    var lines = sorted.map(function (r) { return { r: r, isRef: false }; });
    lines.push({ isRef: true, r: {
      row: "", name: "Reference: " + ref.animal.name, mass_kg: ref.animal.mass_kg, L_m: ref.animal.L_m,
      rel_leg_length: ref.animal.rel_leg_length, d_m: ref.models.A.d_m, models: ref.models, warnings: [],
      max_estimate: ref.max_estimate,
      segments_assumed: false, drawable: false
    } });
    lines.forEach(function (line) {
      var r = line.r;
      var tr = el("tr", { cls: line.isRef ? "reference" : "" });
      var playCell = el("td", { cls: "left" });
      if (!line.isRef) {
        var selected = state.scene && state.scene.user_row === r.row;
        var b = el("button", { cls: "btn small", text: "Play", attrs: { type: "button", "aria-pressed": selected ? "true" : "false" } });
        b.setAttribute("aria-label", "Play row " + r.row + ", " + r.name);
        if (!r.drawable) { b.disabled = true; b.title = "This leg cannot be drawn; the numbers are still valid."; }
        b.addEventListener("click", function () { playRow(r.row); });
        playCell.appendChild(b);
        if (selected) { tr.className = "selected"; }
      }
      tr.appendChild(playCell);
      tr.appendChild(el("td", { cls: "num", text: r.row }));
      var name = el("th", { attrs: { scope: "row" }, text: r.name });
      name.title = r.name;
      tr.appendChild(name);
      tr.appendChild(el("td", { cls: "num", text: fmt(r.mass_kg, 3) }));
      tr.appendChild(el("td", { cls: "num", text: fmt(r.L_m * 1000, 1) }));
      tr.appendChild(el("td", { cls: "num", text: fmt(r.rel_leg_length, 3) }));
      tr.appendChild(el("td", { cls: "num", text: fmt(r.d_m, 3) }));
      MAX_COLS.forEach(function (c, j) {
        tr.appendChild(el("td", { cls: "num" + (j === 0 ? " group-start" : ""), text: fmt(maxValue(r, c), c[4]) }));
      });
      EARLIER.forEach(function (key) {
        MODEL_COLS.forEach(function (c, j) {
          tr.appendChild(el("td", { cls: "num" + (j === 0 ? " group-start" : ""), text: fmt(r.models[key][c[0]], c[3]) }));
        });
      });
      var flags = [];
      if (r.max_estimate.status !== "ok") { flags.push("no maximum estimate"); }
      else if (r.max_estimate.borrowed) { flags.push("muscle fraction borrowed"); }
      else if (r.max_estimate.f.kind === "user") { flags.push("muscle fraction from your table"); }
      if (r.segments_assumed) { flags.push("segments assumed"); }
      ["A", "B"].forEach(function (key) {
        if (r.models[key].k_le_12 === false) { flags.push("Model " + key + " force not believable"); }
      });
      if (!line.isRef && !r.drawable) { flags.push("cannot be drawn"); }
      if (line.isRef) { flags.push("one measured animal"); }
      tr.appendChild(el("td", { cls: "flags", text: flags.join("; ") }));
      body.appendChild(tr);
    });
    res.rows.forEach(function (r) {
      (r.warnings || []).forEach(function (w) {
        warnings.appendChild(el("li", { text: "Row " + r.row + " (" + r.name + "): " + w }));
      });
    });
    table.appendChild(body);
    drawBars();
  }

  function drawBars() {
    var res = state.result;
    if (!res || !state.meta) { return; }
    var canvas = $("bars"), ctx = canvas.getContext("2d"), css = state.css;
    var width = Math.max(320, canvas.parentNode.clientWidth);
    var ref = res.reference;
    var groups = [{ name: "Reference: " + ref.animal.name, models: ref.models, max_estimate: ref.max_estimate, isRef: true }];
    res.rows.slice(0, MAX_BAR_GROUPS).forEach(function (r) {
      groups.push({ name: r.name, models: r.models, max_estimate: r.max_estimate, isRef: false });
    });
    $("bars-hint").textContent = "Horizontal leap distance in metres, one bar per model (top to bottom: " +
      MODEL_ORDER.map(shortLabel).join(", ") + "). The thin line on the maximum estimate runs from its low to its high value. The shaded band on the reference row is the published lab range (" +
      ref.published_range.min_m + " to " + ref.published_range.max_m + " m, running jumps, not maxima)." +
      (res.rows.length > MAX_BAR_GROUPS ? " Showing the first " + MAX_BAR_GROUPS + " of " + res.rows.length + " animals; the table has all of them." : "");

    var labelW = Math.min(210, Math.max(120, width * 0.22)), right = 170, topPad = 34, barH = 11, gap = 3, groupGap = 16;
    var groupH = MODEL_ORDER.length * (barH + gap) - gap + groupGap;
    var height = topPad + groups.length * groupH + 34;
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    canvas.style.height = height + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = css.surface;
    ctx.fillRect(0, 0, width, height);

    // legend
    var lx = labelW;
    ctx.font = "12px system-ui, sans-serif"; ctx.textBaseline = "alphabetic"; ctx.textAlign = "left";
    MODEL_ORDER.forEach(function (key) {
      ctx.fillStyle = colour(key);
      roundRect(ctx, lx, 8, 12, 12, 3); ctx.fill();
      ctx.fillStyle = css.ink;
      ctx.fillText(shortLabel(key), lx + 17, 19);
      lx += 17 + ctx.measureText(shortLabel(key)).width + 18;
    });

    var top = 0;
    groups.forEach(function (g) {
      MODEL_ORDER.forEach(function (k) { var m = modelOf(g, k); if (m) { top = Math.max(top, m.max_range_m); } });
      if (modelOf(g, MAX)) { top = Math.max(top, g.max_estimate.range_m.high); }
    });
    top = Math.max(top, ref.published_range.max_m);
    var plotW = width - labelW - right, scale = plotW / top;
    var step = niceStep(scale), digits = step < 0.1 ? 2 : (step < 1 ? 1 : 0);
    var axisY = topPad + groups.length * groupH - groupGap / 2;

    for (var k = 0; k * step <= top + 1e-9; k++) {
      var x = labelW + k * step * scale;
      ctx.strokeStyle = css.line; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x + 0.5, topPad - 4); ctx.lineTo(x + 0.5, axisY + 5); ctx.stroke();
      ctx.fillStyle = css.muted; ctx.textAlign = "center"; ctx.font = "12px system-ui, sans-serif";
      ctx.fillText((k * step).toFixed(digits) + " m", x, axisY + 20);
    }
    groups.forEach(function (g, gi) {
      var y0 = topPad + gi * groupH;
      if (g.isRef) {
        ctx.fillStyle = css.strong; ctx.globalAlpha = 0.35;
        ctx.fillRect(labelW + ref.published_range.min_m * scale, y0 - 4,
          (ref.published_range.max_m - ref.published_range.min_m) * scale, groupH - groupGap + 8);
        ctx.globalAlpha = 1;
      }
      ctx.fillStyle = css.ink; ctx.textAlign = "right"; ctx.font = (g.isRef ? "600 " : "") + "12.5px system-ui, sans-serif";
      var label = g.name;
      while (label.length > 4 && ctx.measureText(label).width > labelW - 14) { label = clip(label, label.length - 1); }
      ctx.fillText(label, labelW - 10, y0 + (groupH - groupGap) / 2 + 4);
      MODEL_ORDER.forEach(function (key, mi) {
        var m = modelOf(g, key), y = y0 + mi * (barH + gap);
        ctx.textAlign = "left"; ctx.font = "11.5px ui-monospace, Menlo, monospace";
        if (!m) { ctx.fillStyle = css.muted; ctx.fillText("no estimate", labelW + 6, y + barH - 1); return; }
        var v = m.max_range_m, end = v;
        ctx.fillStyle = colour(key);
        ctx.fillRect(labelW, y, Math.max(1, v * scale), barH);
        if (key === MAX) {             // low to high estimate: a thin line with end ticks
          var lo = g.max_estimate.range_m.low, hi = g.max_estimate.range_m.high;
          ctx.fillStyle = css.ink;
          ctx.fillRect(labelW + lo * scale, y + barH / 2 - 1, (hi - lo) * scale, 2);
          ctx.fillRect(labelW + lo * scale, y + 1, 2, barH - 2); ctx.fillRect(labelW + hi * scale - 2, y + 1, 2, barH - 2);
          end = hi;
        }
        ctx.fillStyle = css.ink;
        ctx.fillText(v.toFixed(2) + " m" + (key === MAX ? " (" + g.max_estimate.range_m.low.toFixed(2) + " to " + g.max_estimate.range_m.high.toFixed(2) + ")" : ""),
          labelW + end * scale + 6, y + barH - 1);
      });
    });
    ctx.strokeStyle = css.strong; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(labelW, topPad - 4); ctx.lineTo(labelW, axisY + 5); ctx.stroke();
  }

  function playRow(row) {
    state.framesRow = row;
    analyse(!reduceMotion.matches).then(function (ok) {
      if (ok) {
        setView("versus");
        $("sim-title").scrollIntoView({ behavior: reduceMotion.matches ? "auto" : "smooth", block: "start" });
      }
    });
  }

  // ---------- inputs ----------
  function useFile(file, name, autoplay) {
    if (!file) { return Promise.resolve(false); }
    name = name || file.name || "table.csv";
    var lim = state.meta ? state.meta.limits : null;
    if (lim && file.size > lim.max_body_bytes) {
      showErrors({ problems: [{ message: "The file is larger than the limit of " + Math.round(lim.max_body_bytes / (1024 * 1024)) + " MB." }] }, name);
      setDrop("error", name + " is too large.");
      return Promise.resolve(false);
    }
    // a file that cannot be used must not throw away the table that is already on the page
    var before = state.source, beforeRow = state.framesRow;
    state.source = { kind: "file", file: file, name: name };
    if (autoplay !== "keep-row") { state.framesRow = null; }
    return analyse(autoplay === true).then(function (ok) {
      if (!ok && state.source && state.source.file === file) { state.source = before; state.framesRow = beforeRow; }
      return ok;
    });
  }

  function manualRow() {
    var row = {};
    [["m-name", "name"], ["m-mass", "mass_kg"], ["m-l1", "L1_mm"], ["m-l2", "L2_mm"], ["m-l3", "L3_mm"], ["m-total", "leg_length_mm"],
      ["m-f", "muscle_fraction"], ["m-group", "taxon_group"]]
      .forEach(function (pair) {
        var v = $(pair[0]).value.trim();
        if (v !== "") { row[pair[1]] = v; }
      });
    return row;
  }

  function typingIn(target) {
    var tag = target && target.tagName ? target.tagName.toLowerCase() : "";
    return tag === "textarea" || tag === "select" || (tag === "input" && ["text", "search", "number"].indexOf(target.type) >= 0);
  }

  function wire() {
    $("play").addEventListener("click", function () { if (state.playing) { pause(); } else { play(); } });
    $("restart").addEventListener("click", function () { if (state.scene) { state.clip = 0; play(); } });
    $("step-back").addEventListener("click", function () { stepFrames(-1); });
    $("step-forward").addEventListener("click", function () { stepFrames(1); });
    $("scrub").addEventListener("input", function () { seek(parseInt($("scrub").value, 10) / SCRUB_MAX); });
    document.querySelectorAll('input[name="speed"]').forEach(function (radio) {
      radio.addEventListener("change", function () { if (radio.checked) { state.speed = parseFloat(radio.value); draw(); } });
    });
    document.querySelectorAll('input[name="sm-mass"]').forEach(function (radio) {
      radio.addEventListener("change", function () { if (radio.checked) { state.smMass = radio.value; renderSameMuscle(); } });
    });
    document.querySelectorAll('input[name="view"]').forEach(function (radio) {
      radio.addEventListener("change", function () { if (radio.checked) { setView(radio.value); } });
    });
    document.querySelectorAll('input[name="focus"]').forEach(function (radio) {
      radio.addEventListener("change", function () { if (radio.checked) { state.focus = radio.value; layoutAndDraw(); } });
    });
    $("theme").addEventListener("click", function () { setTheme(state.theme === "dark" ? "light" : "dark"); });
    $("record").addEventListener("click", function () {
      if (state.recorder) { stopRecording(); pause(); return; }
      if (!canRecord()) {
        $("rec-status").textContent = "This browser cannot record the picture as a video. Use the video rendered by Python (the link beside this message).";
        return;
      }
      startRecording();
    });

    // keyboard: Space play/pause, arrows step, Home restart (not while typing in a field)
    document.addEventListener("keydown", function (e) {
      if (e.altKey || e.ctrlKey || e.metaKey || typingIn(e.target) || !state.scene || state.tab !== "sim") { return; }
      var tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
      var onControl = tag === "input" || tag === "button" || tag === "a" || tag === "summary";
      if (e.key === " " && !onControl) {
        e.preventDefault();
        if (state.playing) { pause(); } else { play(); }
      } else if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && tag !== "input") {
        e.preventDefault();
        stepFrames((e.key === "ArrowRight" ? 1 : -1) * (e.shiftKey ? 10 : 1));
      } else if (e.key === "Home" && tag !== "input") {
        e.preventDefault();
        seek(0);
      }
    });

    $("crouch").addEventListener("input", function () { $("crouch-out").textContent = currentC(); });
    $("crouch").addEventListener("change", function () { analyse(false); });

    $("file").addEventListener("change", function () { useFile($("file").files[0], null, !reduceMotion.matches); $("file").value = ""; });
    var drop = $("drop"), depth = 0;
    drop.addEventListener("dragenter", function (e) { e.preventDefault(); depth++; drop.classList.add("over"); });
    drop.addEventListener("dragover", function (e) { e.preventDefault(); });
    drop.addEventListener("dragleave", function () { depth = Math.max(0, depth - 1); if (!depth) { drop.classList.remove("over"); } });
    drop.addEventListener("drop", function (e) {
      e.preventDefault();
      depth = 0; drop.classList.remove("over");
      if (e.dataTransfer && e.dataTransfer.files.length) { useFile(e.dataTransfer.files[0], null, !reduceMotion.matches); }
    });
    // a file dropped beside the box must not make the browser leave the page
    ["dragover", "drop"].forEach(function (name) { window.addEventListener(name, function (e) { e.preventDefault(); }); });

    $("manual").addEventListener("submit", function (e) {
      e.preventDefault();
      var row = manualRow();
      var before = state.source, beforeRow = state.framesRow, rows = state.manualRows.concat([row]);
      state.source = { kind: "rows", rows: rows };
      state.framesRow = rows.length;
      analyse(!reduceMotion.matches).then(function (ok) {
        if (ok) {
          state.manualRows = rows;
          ["m-name", "m-mass", "m-l1", "m-l2", "m-l3", "m-total", "m-f", "m-group"].forEach(function (id) { $(id).value = ""; });
        } else {
          state.source = before;
          state.framesRow = beforeRow;
        }
      });
    });
    $("clear").addEventListener("click", function () {
      state.source = null; state.manualRows = []; state.framesRow = null;
      hideErrors();
      loadReference(false);
    });

    $("download").addEventListener("click", function () {
      if (!state.result) { return; }
      // the table with the maximum-estimate columns (Python writes both forms)
      // (Python writes both halves; here they are only pasted side by side, line for line)
      var left = state.result.results_csv.split("\n"), right = state.result.max_columns_csv.split("\n");
      var text = left.map(function (line, i) { return line === "" ? "" : line + "," + right[i]; }).join("\n");
      saveBlob(new Blob([text], { type: "text/csv" }), "leap_results.csv");
    });

    var resizeTimer = null;
    window.addEventListener("resize", function () {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(function () { layoutAndDraw(); drawBars(); drawSameMuscle(); drawLeg(); }, 80);
    });
  }

  // ---------- tabs ----------
  // Two panels: the simulator, and "Bones and inputs" (what Models A and B were built from).
  function setTab(tab, byUser) {
    state.tab = TABS.indexOf(tab) >= 0 ? tab : "sim";
    TABS.forEach(function (name) {
      var on = name === state.tab, button = $("tab-" + name);
      button.setAttribute("aria-selected", on ? "true" : "false");
      button.tabIndex = on ? 0 : -1;
      $("panel-" + name).hidden = !on;
    });
    var done;
    if (state.tab === "bones") {
      if (state.recorder) { stopRecording(); }
      pause();
      done = loadInputs();
    } else {
      layoutAndDraw();
      drawBars();
      done = Promise.resolve(true);
    }
    if (byUser) { writeAddress(); done.then(writeAddress); }
    return done;
  }
  // The address bar follows the tab, the animal and the model, so a view can be linked to.
  function writeAddress() {
    var q = new URLSearchParams(window.location.search);
    ["tab", "animal", "model", "zoom"].forEach(function (name) { q.delete(name); });
    if (state.tab === "bones") {
      q.set("tab", "bones");
      if (state.banimal) { q.set("animal", state.banimal); }
      q.set("model", state.bmodel);
    }
    var text = q.toString();
    window.history.replaceState(null, "", window.location.pathname + (text ? "?" + text : "") +
      (state.tab === "bones" ? "#bones" : ""));
  }

  // ---------- Bones and inputs ----------
  // Every text and number of this tab is written by leapsim.bones (GET /api/inputs); the picture
  // addresses come from there too. This part only puts them on the page.
  function currentAnimal() {
    var list = state.inputs ? state.inputs.animals : [];
    for (var i = 0; i < list.length; i++) { if (list[i].id === state.banimal) { return list[i]; } }
    return null;
  }
  function loadInputs() {
    var c = currentC();
    if (state.inputs && state.inputsC === c) { renderBones(); return Promise.resolve(true); }
    $("bones-status").textContent = "Loading the measurements…";
    return getJson("/api/inputs?c=" + encodeURIComponent(c)).then(function (r) {
      if (!r.ok) {
        $("bones-status").textContent = (r.data.problems && r.data.problems[0] && r.data.problems[0].message) || "The measurements could not be loaded.";
        return false;
      }
      state.inputs = r.data;
      state.inputsC = c;
      state.shownAnimal = null;
      if (!currentAnimal()) { state.banimal = r.data.animals.length ? r.data.animals[0].id : null; }
      if (r.data.chain_models.indexOf(state.bmodel) < 0) { state.bmodel = r.data.chain_models[0]; }
      checkRadio("bmodel", state.bmodel);
      $("bones-status").textContent = "";
      buildAnimalPick();
      renderBones();
      return true;
    }).catch(function () {
      $("bones-status").textContent = UNREACHABLE.problems[0].message;
      return false;
    });
  }
  function buildAnimalPick() {
    var box = $("animal-pick");
    while (box.children.length > 1) { box.removeChild(box.lastChild); }
    state.inputs.animals.forEach(function (a) {
      var input = el("input", { attrs: { type: "radio", name: "banimal", value: a.id } });
      input.checked = a.id === state.banimal;
      input.addEventListener("change", function () {
        if (input.checked) { state.banimal = a.id; renderBones(); writeAddress(); }
      });
      box.appendChild(el("label", {}, [input, document.createTextNode(" "), el("span", { text: a.title + " " + a.id })]));
    });
  }
  function paras(node, texts, cls) {
    texts.forEach(function (t) { if (t) { node.appendChild(el("p", { text: t, cls: cls })); } });
  }
  function kindTag(kind, label) { return el("span", { cls: "kind " + kind, text: label }); }

  function renderBones() {
    var data = state.inputs, a = currentAnimal();
    if (!data) { return; }
    $("bones-body").hidden = !a;
    $("bones-measure").hidden = !a;
    $("bones-chain").hidden = !a;
    if (a && state.shownAnimal !== a.id) {
      state.shownAnimal = a.id;
      renderAnimal(a);
    }
    if (a) { renderChain(a); drawLeg(); }
    renderBlocked();
  }

  function renderAnimal(a) {
    var data = state.inputs, who = $("bones-who");
    clear(who);
    var name = el("h3", { cls: "who-name" });
    if (a.common_name) {
      name.appendChild(document.createTextNode(a.title + " "));
      name.appendChild(el("i", { text: "(" + a.species + ")" }));
    } else {
      name.appendChild(el("i", { text: a.species }));
    }
    who.appendChild(name);
    var facts = ["Animal " + a.id, a.specimen ? "specimen " + a.specimen : null, "ONE individual", "in this project: " + a.role];
    who.appendChild(el("p", { cls: "who-facts", text: facts.filter(Boolean).join(" · ") }));
    if (a.is_anchor) { who.appendChild(el("p", { cls: "who-flag", text: "This is the calibration animal: the push-off force of the earlier Models A and B is fitted on it. The maximum estimate (Model C) is not fitted to any jump." })); }
    if (a.is_reference) { who.appendChild(el("p", { cls: "who-flag", text: "This is the reference lemur that leaps on the Simulator tab." })); }
    $("bones-ai").textContent = a.ai_note;

    // the pictures, each with its caption; a picture is only ever shown with its credit
    var figures = $("figures"), waits = [];
    clear(figures);
    a.images.forEach(function (image) {
      if (!image.available) { return; }
      var img = el("img", { attrs: { src: image.url, alt: image.alt, width: image.width, height: image.height } });
      var button = el("button", { cls: "fig-open", attrs: { type: "button", "aria-label": "Enlarge the picture: " + image.title + ", " + a.title + " " + a.id } },
        [img, el("span", { cls: "enlarge", text: "Click to enlarge" })]);
      button.addEventListener("click", function () { openZoom(a, image, button); });
      waits.push(new Promise(function (resolve) {
        img.addEventListener("load", function () {
          if (!img.naturalWidth) { button.classList.add("broken"); }
          resolve();
        });
        img.addEventListener("error", function () {
          button.classList.add("broken");
          button.disabled = true;
          button.lastChild.textContent = "The picture could not be loaded";
          resolve();
        });
      }));
      var caption = el("figcaption", {}, [el("strong", { text: image.title + ": " + a.title + ", " + a.species + " (" + a.specimen + ")" })]);
      paras(caption, [image.what, image.marks]);
      paras(caption, [image.ai_note], "cap-ai");
      paras(caption, [image.credit], "cap-credit");
      figures.appendChild(el("figure", { cls: "fig" }, [button, caption]));
    });
    state.imageWaits = waits;
    figures.hidden = waits.length === 0;
    var absent = $("bones-absent");
    absent.hidden = waits.length === a.images.length;
    absent.textContent = absent.hidden ? "" : (data.images_note || "A picture of this animal is not on this computer: " +
      a.images.filter(function (i) { return !i.available; }).map(function (i) { return i.file; }).join(", ") + ".");

    var credit = $("credit-text"), att = a.attribution;
    clear(credit);
    $("bones-credit").hidden = !att;
    if (att) {
      paras(credit, [att.figures_note, att.terms,
        "Specimen " + att.specimen + ", " + att.species + ". MorphoSource media " + att.media + ", " + att.doi,
        "Citation asked for by the provider: “" + att.citation + "”", att.origin, att.paper,
        "These texts are read from " + att.files.join(" and ") + "."]);
    }

    // measurements
    $("leg-sub").textContent = a.diagram.total;
    $("leg-note").textContent = a.diagram.note;
    $("measure-sub").textContent = a.title + " " + a.id + ". Lengths are the mean of the two landmark rounds (" + data.sources.segments + ").";
    var table = $("measure-table");
    clear(table);
    table.appendChild(el("thead", {}, [el("tr", {}, ["What", "Value", "How it was obtained"].map(function (h, i) {
      return el("th", { text: h, cls: i === 1 ? "" : "left", attrs: { scope: "col" } });
    }))]));
    var body = el("tbody");
    a.table.forEach(function (r) {
      body.appendChild(el("tr", {}, [
        el("th", { text: r.label, attrs: { scope: "row" } }), el("td", { text: r.value, cls: "num" }),
        el("td", { cls: "note" }, [kindTag(r.kind, r.kind_label), document.createTextNode(" " + r.note)])]));
    });
    table.appendChild(body);

    var rounds = $("rounds-table"), has = !!a.rounds;
    clear(rounds);
    rounds.parentNode.hidden = !has;
    $("rounds-what").textContent = has ? a.rounds.what : "The landmark files (data/landmarks/) are not on this computer, so the two rounds cannot be shown.";
    $("rounds-rule").textContent = has ? a.rounds.rule : "";
    $("rounds-rule").className = "rule " + (has && a.rounds.agree ? "met" : "unmet");
    if (has) {
      rounds.appendChild(el("thead", {}, [el("tr", {}, ["Segment", "Round 1", "Round 2", "Difference", "Within the rule"].map(function (h, i) {
        return el("th", { text: h, cls: i === 0 ? "left" : "", attrs: { scope: "col" } });
      }))]));
      var rb = el("tbody");
      a.rounds.rows.forEach(function (r) {
        rb.appendChild(el("tr", {}, [
          el("th", { text: r.label, attrs: { scope: "row" } }), el("td", { text: r.r1, cls: "num" }),
          el("td", { text: r.r2, cls: "num" }), el("td", { text: r.diff, cls: "num" }),
          el("td", { text: r.ok ? "yes" : "NO", cls: r.ok ? "yes" : "no" })]));
      });
      rounds.appendChild(rb);
    }
  }

  function renderChain(a) {
    var data = state.inputs, chain = a.models[state.bmodel], list = $("chain");
    var isMax = state.bmodel === "C";
    $("chain-sub").textContent = chain.label + ", for the " + (a.common_name || a.species) + " " + a.id +
      ". Read the cards in order: each number is made from the ones before it." +
      (isMax && chain.status !== "ok" ? " No estimate is made for this animal: the chain stops at the missing value." : "") +
      (chain.same_as_anchor ? " This is the calibration animal, so Model B gives the same numbers as Model A." : "");
    clear(list);
    chain.steps.forEach(function (s) {
      var item = el("li", { cls: "step " + s.kind }, [
        el("div", { cls: "step-top" }, [el("span", { cls: "step-label", text: s.label }), kindTag(s.kind, s.kind_label)]),
        el("p", { cls: "step-value", text: s.value }),
        el("p", { cls: "step-detail", text: s.detail }),
        el("p", { cls: "step-source", text: "From: " + s.source })]);
      list.appendChild(item);
    });
    $("chain-warning").textContent = data.chain_notes[state.bmodel];
    var uses = isMax ? data.max_inputs : data.inputs;
    [["use-measured", uses.measured], ["use-assumed", uses.assumed], ["use-unused", uses.not_used]].forEach(function (pair) {
      var ul = $(pair[0]);
      clear(ul);
      pair[1].forEach(function (t) { ul.appendChild(el("li", { text: t })); });
    });
  }

  function renderBlocked() {
    var data = state.inputs, box = $("blocked-cards");
    $("bones-blocked").hidden = data.blocked.length === 0;
    clear(box);
    $("blocked-sub").textContent = plural(data.blocked.length, "planned animal") +
      " could not be measured. No leg length is filled in for them and they are in no result.";
    data.blocked.forEach(function (b) {
      box.appendChild(el("article", { cls: "blocked-card", attrs: { "aria-label": b.id + ", not measured" } }, [
        el("div", { cls: "no-picture", text: "No picture: no landmark was saved" }),
        el("div", { cls: "blocked-text" }, [
          el("h3", {}, [el("i", { text: b.species }), document.createTextNode(" " + b.id + " "), el("span", { cls: "kind blocked", text: b.status })]),
          el("p", { text: b.reason }),
          el("p", { cls: "step-source", text: "Adult body mass " + b.mass + " (measured). Planned role: " + b.role + ". Reason from " + b.file + "." })])]));
    });
  }

  // The leg diagram: the points (in mm) come from Python; here they are only scaled to the canvas.
  function drawLeg() {
    var a = currentAnimal();
    if (!a || state.tab !== "bones") { return; }
    var d = a.diagram, canvas = $("leg"), ctx = canvas.getContext("2d"), css = state.css;
    var width = Math.max(280, canvas.parentNode.clientWidth), height = 400;
    var padX = width < 460 ? 112 : 150, padT = 34, padB = 78, b = d.bounds;
    var scale = Math.min((width - 2 * padX) / (b[2] - b[0]), (height - padT - padB) / (b[3] - b[1]));
    var left = (width - (b[2] - b[0]) * scale) / 2;
    function px(p) { return [left + (p[0] - b[0]) * scale, padT + (b[3] - p[1]) * scale]; }
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    canvas.style.height = height + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = css.surface;
    ctx.fillRect(0, 0, width, height);
    var accent = cssVar("--accent", "#23463a");

    ctx.lineCap = "round";
    d.segments.forEach(function (s) {
      var p = px(s.from), q = px(s.to), m = px(s.mid);
      ctx.strokeStyle = css.strong; ctx.lineWidth = 9;
      ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.stroke();
      ctx.strokeStyle = css.surface; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.stroke();
      var x = m[0], y = m[1];
      if (s.side === "right") { ctx.textAlign = "left"; x += 18; y -= 20; }
      else if (s.side === "left") { ctx.textAlign = "right"; x -= 18; y -= 20; }
      else { ctx.textAlign = "center"; y += 26; }
      ctx.textBaseline = "middle";
      ctx.fillStyle = css.muted; ctx.font = "600 12px system-ui, sans-serif";
      ctx.fillText(s.label, x, y);
      ctx.fillStyle = css.ink; ctx.font = "600 15px ui-monospace, Menlo, monospace";
      ctx.fillText(s.value, x, y + 17);
    });
    d.joints.forEach(function (j, i) {
      var p = px(j.xy);
      ctx.fillStyle = accent; ctx.strokeStyle = css.surface; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(p[0], p[1], 6, 0, 2 * Math.PI); ctx.fill(); ctx.stroke();
      ctx.fillStyle = css.ink; ctx.font = "600 12px system-ui, sans-serif"; ctx.textBaseline = "middle";
      if (i === 0) { ctx.textAlign = "center"; ctx.fillText(j.label, p[0], p[1] - 16); }
      else if (i === 2) { ctx.textAlign = "right"; ctx.fillText(j.label, p[0] - 12, p[1]); }
      else { ctx.textAlign = "left"; ctx.fillText(j.label, p[0] + 12, p[1]); }
    });
    // scale bar
    var bar = d.scale_bar.mm * scale, bx = 16, by = height - 20;
    ctx.strokeStyle = css.ink; ctx.lineWidth = 2; ctx.lineCap = "butt";
    ctx.beginPath(); ctx.moveTo(bx, by - 5); ctx.lineTo(bx, by); ctx.lineTo(bx + bar, by); ctx.lineTo(bx + bar, by - 5); ctx.stroke();
    ctx.fillStyle = css.ink; ctx.font = "600 12px system-ui, sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "bottom";
    ctx.fillText(d.scale_bar.label, bx + bar + 8, by + 3);
  }

  // The enlarged picture: a dialog on this page (Esc or the button closes it), never a new window.
  var zoomOpener = null;
  function openZoom(a, image, opener) {
    var dialog = $("zoom"), caption = $("zoom-caption"), att = a.attribution;
    zoomOpener = opener || null;
    $("zoom-title").textContent = image.title + ": " + a.title + ", " + a.species + " (" + a.specimen + ")";
    var img = $("zoom-img");
    img.setAttribute("src", image.url);
    img.setAttribute("alt", image.alt);
    img.setAttribute("width", image.width);
    img.setAttribute("height", image.height);
    clear(caption);
    paras(caption, [image.what + " " + image.marks]);
    paras(caption, [image.ai_note], "cap-ai");
    paras(caption, [image.credit + " " + att.terms, "Citation: “" + att.citation + "” " + att.paper], "cap-credit");
    if (typeof dialog.showModal === "function") {
      if (!dialog.open) { dialog.showModal(); }
    } else {
      dialog.setAttribute("open", "");
    }
    $("zoom-close").focus();
  }
  function closeZoom() {
    var dialog = $("zoom");
    if (typeof dialog.close === "function") { if (dialog.open) { dialog.close(); } } else { dialog.removeAttribute("open"); }
    if (zoomOpener && document.body.contains(zoomOpener)) { zoomOpener.focus(); }
    zoomOpener = null;
  }
  function zoomByKind(kind) {
    var a = currentAnimal();
    if (!a) { return; }
    a.images.forEach(function (image, i) {
      if (image.kind === kind && image.available) { openZoom(a, image, $("figures").querySelectorAll(".fig-open")[i] || null); }
    });
  }

  function wireBones() {
    var tabs = TABS.map(function (name) { return $("tab-" + name); });
    tabs.forEach(function (button, i) {
      button.addEventListener("click", function () { setTab(TABS[i], true); });
      button.addEventListener("keydown", function (e) {
        var next = null;
        if (e.key === "ArrowRight") { next = (i + 1) % TABS.length; }
        else if (e.key === "ArrowLeft") { next = (i + TABS.length - 1) % TABS.length; }
        else if (e.key === "Home") { next = 0; }
        else if (e.key === "End") { next = TABS.length - 1; }
        if (next === null) { return; }
        e.preventDefault();
        e.stopPropagation();
        setTab(TABS[next], true);
        tabs[next].focus();
      });
    });
    window.addEventListener("hashchange", function () {
      var want = window.location.hash === "#bones" ? "bones" : "sim";
      if (want !== state.tab) { setTab(want, false); }
    });
    document.querySelectorAll('input[name="bmodel"]').forEach(function (radio) {
      radio.addEventListener("change", function () {
        if (radio.checked) { state.bmodel = radio.value; renderBones(); writeAddress(); }
      });
    });
    $("zoom-close").addEventListener("click", closeZoom);
    $("zoom").addEventListener("click", function (e) { if (e.target === $("zoom")) { closeZoom(); } });
    $("zoom").addEventListener("close", function () {
      if (zoomOpener && document.body.contains(zoomOpener)) { zoomOpener.focus(); }
      zoomOpener = null;
    });
  }

  // ---------- start, and the address-bar parameters ----------
  // ?t=0..1 (position in the clip) &autoplay=0 &demo=template|invalid &view=closeup|models|versus
  // &theme=light|dark &row=N (which row of the demo table to draw). They make a moment of the page
  // reproducible, for screenshots. For the second tab: ?tab=bones (or #bones) &animal=LCAT_6848
  // &model=C|A|B &zoom=skeleton|leg (the enlarged picture, open).
  function start() {
    var theme = params.get("theme");
    if (THEMES.indexOf(theme) < 0) {
      theme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
    setTheme(theme);
    wire();
    wireBones();
    setupRecording();

    var tab = params.get("tab"), model = params.get("model"), zoom = params.get("zoom");
    if (TABS.indexOf(tab) < 0) { tab = window.location.hash === "#bones" ? "bones" : "sim"; }
    if (model === "A" || model === "B" || model === "C") { state.bmodel = model; checkRadio("bmodel", model); }
    state.banimal = params.get("animal");
    var bonesReady = tab !== "bones" ? Promise.resolve(true) : setTab("bones", false).then(function (ok) {
      if (ok && zoom) { zoomByKind(zoom); }
      return Promise.all(state.imageWaits);
    });

    var demo = params.get("demo"), row = parseInt(params.get("row"), 10);
    var t = params.get("t") === null ? NaN : parseFloat(params.get("t"));
    var autoplay = params.get("autoplay") !== "0" && !isFinite(t) && !reduceMotion.matches && tab === "sim";
    loadReference(false).then(function (ok) {
      if (!ok) { return false; }
      if (demo === "template") {
        return fetch("/api/template").then(function (resp) { return resp.blob(); }).then(function (blob) {
          state.framesRow = isFinite(row) ? row : null;
          return useFile(blob, "leap_template.csv", "keep-row");
        });
      }
      if (demo === "invalid") {
        return useFile(new Blob([INVALID_DEMO], { type: "text/csv" }), "broken_example.csv", false);
      }
      return true;
    }).then(function () {
      if (!state.scene) { return; }
      var view = params.get("view");
      if (view) { setView(view); }
      if (isFinite(t)) {
        seek(t);
      } else if (autoplay) {
        state.clip = 0; play();
      }
      return bonesReady;
    }).then(function () {
      if (state.scene) { document.documentElement.setAttribute("data-ready", "1"); }
    });
  }

  start();
})();
