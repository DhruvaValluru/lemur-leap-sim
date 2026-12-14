// Lemur leap simulator page.
// This script only DRAWS. Every number and every joint position arrives from the Python side
// (/api/reference and /api/analyze); there is no model formula in this file.
// Text that came from a file or a form is put on the page with textContent or drawn on a
// canvas, never parsed as markup.
"use strict";

(function () {
  var MODEL_ORDER = ["force_limited", "B", "A"];   // display order: the force-limited leap first
  var DRAW_ORDER = ["A", "B", "force_limited"];    // drawn last = on top
  var HOLD_S = 0.8;                                // wall-clock pause on the last frame
  var MAX_BAR_GROUPS = 40;
  var INK = "#1f2420";
  var MUTED = "#5b625c";

  var $ = function (id) { return document.getElementById(id); };
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  var state = {
    meta: null,          // labels, colours, limits (from /api/reference)
    reference: null,     // reference lemur numbers
    result: null,        // last /api/analyze answer, or null
    scene: null,         // frames being drawn
    boxes: null,         // bounding box of every actor over the whole leap
    visible: { A: true, B: true, force_limited: true },
    sameScale: true,
    closeup: true,       // extra lane on its own scale: the reference lemur's force-limited leap
    speed: 0.25,
    playing: false,
    simTime: 0,          // seconds of leap time
    held: 0,
    lastTick: null,
    source: null,        // {kind: "file", file} or {kind: "rows", rows}
    manualRows: [],
    framesRow: null,
    queue: Promise.resolve()   // requests run one after another; none is dropped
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
  function cssVar(name, fallback) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fallback;
  }
  function colour(key) { return state.meta.model_colours[key]; }
  function shortLabel(key) { return state.meta.model_short[key]; }
  function currentC() { return parseFloat($("crouch").value).toFixed(2); }

  // ---------- talking to the Python side ----------
  function getJson(url, options) {
    return fetch(url, options).then(function (resp) {
      return resp.json().then(function (data) { return { ok: resp.ok, status: resp.status, data: data }; });
    });
  }

  function loadReference() {
    setStatus("Calculating the reference lemur…");
    return getJson("/api/reference?c=" + encodeURIComponent(currentC())).then(function (r) {
      if (!r.ok) { showErrors(r.data); setStatus(""); return; }
      hideErrors();
      state.meta = r.data;
      state.reference = r.data.reference;
      state.result = null;
      buildLegend();
      renderLimitsHint();
      renderReference(r.data.reference, r.data.notes);
      setScene(r.data.scene, !reduceMotion.matches);
      renderResults();
      setStatus("");
    }).catch(function () {
      setStatus("");
      showErrors({ problems: [{ message: "Could not reach the local server. Is python -m leapsim.app still running?" }] });
    });
  }

  // Requests are queued: one made while another is in flight (for example a crouch change)
  // runs afterwards with the slider value and the table of that moment. Resolves true on success.
  function analyse(autoplay) {
    var next = state.queue.then(function () { return analyseNow(autoplay); });
    state.queue = next.catch(function () { return false; });
    return next;
  }

  function analyseNow(autoplay) {
    var src = state.source;
    if (!src) { return loadReference(); }
    setStatus("Calculating…");
    var request;
    if (src.kind === "file") {
      var q = "?c=" + encodeURIComponent(currentC()) + "&filename=" + encodeURIComponent(src.file.name);
      if (state.framesRow !== null) { q += "&frames_row=" + encodeURIComponent(state.framesRow); }
      request = getJson("/api/analyze" + q, {
        method: "POST", headers: { "Content-Type": "text/csv" }, body: src.file
      });
    } else {
      var payload = { rows: src.rows, c: currentC() };
      if (state.framesRow !== null) { payload.frames_row = state.framesRow; }
      request = getJson("/api/analyze", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
      });
    }
    return request.then(function (r) {
      if (!r.ok) {
        showErrors(r.data);
        setStatus("");
        return false;
      }
      hideErrors();
      state.result = r.data;
      state.reference = r.data.reference;
      renderReference(r.data.reference, r.data.notes);
      setScene(r.data.scene, autoplay && !reduceMotion.matches);
      renderResults();
      var what = src.kind === "file" ? src.file.name : "typed in";
      setStatus(r.data.n_rows + (r.data.n_rows === 1 ? " animal" : " animals") + " analysed (" + what + "), c = " +
        fmt(r.data.c, 2) + (r.data.ignored_columns.length ? ". Columns not used: " + r.data.ignored_columns.join(", ") : "") + ".");
      return true;
    }).catch(function () {
      setStatus("");
      showErrors({ problems: [{ message: "Could not reach the local server. Is python -m leapsim.app still running?" }] });
      return false;
    });
  }

  function setStatus(text) { $("status").textContent = text; }
  function hideErrors() { $("errors").hidden = true; clear($("error-list")); }
  function showErrors(data) {
    var list = $("error-list");
    clear(list);
    var problems = (data && data.problems && data.problems.length) ? data.problems
      : [{ message: (data && data.error) || "The request failed." }];
    problems.forEach(function (p) { list.appendChild(el("li", { text: p.message })); });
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
      var sw = el("span", { cls: "swatch" });
      sw.style.backgroundColor = colour(key);
      box.appendChild(el("label", { attrs: { for: "show-" + key } },
        [input, sw, el("span", { text: state.meta.model_labels[key] })]));
    });
  }

  function renderLimitsHint() {
    var lim = state.meta.limits;
    $("limits-hint").textContent = "CSV, up to " + lim.max_rows + " animals and " +
      Math.round(lim.max_body_bytes / (1024 * 1024)) + " MB. Each leg part " + lim.segment_range_mm[0] + " to " +
      lim.segment_range_mm[1] + " mm, mass " + lim.mass_range_kg[0] + " to " + lim.mass_range_kg[1] + " kg.";
    var slider = $("crouch");
    slider.min = lim.c_min.toFixed(2);
    slider.max = lim.c_max.toFixed(2);
    // Excel files are offered only when the Python side says it can read them
    $("file").setAttribute("accept", lim.xlsx ? ".csv,.txt,.xlsx,text/csv" : ".csv,.txt,text/csv");
    $("file-what").textContent = lim.xlsx ? "Choose a CSV or Excel (.xlsx) file" : "Choose a CSV file";
  }

  function userRow() {
    if (!state.result || !state.scene || state.scene.user_row === null) { return null; }
    var found = null;
    state.result.rows.forEach(function (r) { if (r.row === state.scene.user_row) { found = r; } });
    return found;
  }

  function renderReference(ref, notes) {
    var a = ref.animal;
    var mine = userRow();
    $("sim-sub").textContent = "Reference: one measured " + a.common_name + " (" + a.name + ", leg " +
      fmt(a.L_m * 1000, 0) + " mm, " + a.mass_kg + " kg), drawn with each model" +
      (mine ? ", above your animal." : ". Upload a table to add your own animal below it.");

    var tiles = $("tiles");
    clear(tiles);
    MODEL_ORDER.forEach(function (key) {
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
        tile.appendChild(el("p", { cls: "flag", text: "Bushbaby calibration: not believable, distance too long." }));
      } else {
        tile.appendChild(el("p", { cls: "flag", text: "Assumption: a published peak force is used as the mean force." }));
      }
      if (mine) {
        tile.appendChild(el("p", { cls: "yours", text: mine.name + ": " + fmt(mine.models[key].max_range_m, 2) + " m" }));
      }
      tile.style.borderLeftColor = colour(key);
      tiles.appendChild(tile);
    });

    var pub = ref.published_range;
    var fl = ref.models.force_limited.max_range_m;
    $("published").textContent = "Published lab running jumps (" + pub.refers_to.replace("FLAG: ", "") + "): " +
      pub.min_m + " to " + pub.max_m + " m, distances set by the experimenters, not maximum leaps. The force-limited leap of the reference lemur, " +
      fmt(fl, 2) + " m, is " + (ref.within_published_range ? "inside" : "outside") + " that range.";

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

  function renderCaption() {
    var list = $("caption");
    clear(list);
    var lines = (state.scene.caption || []).join(" ");
    list.appendChild(el("li", { text: lines }));
    list.appendChild(el("li", { text: "Why the leg folds that way: the model puts the hip on a straight line from the toe along the take-off direction." }));
    list.appendChild(el("li", { text: "Distance is measured from where the hip is at take-off. Leap time is real; the default playback is slowed to 0.25x. Untick Model A and Model B to zoom in on the force-limited leap." }));
  }

  // ---------- the leap canvas ----------
  function setScene(scene, autoplay) {
    state.scene = scene;
    state.boxes = scene.actors.map(function (a) {
      var x0 = Infinity, x1 = -Infinity, y1 = -Infinity, r = a.head_radius_m;
      Object.keys(a.points).forEach(function (name) {
        a.points[name].forEach(function (p) {
          var pad = name === "head" ? r : 0;
          if (p[0] - pad < x0) { x0 = p[0] - pad; }
          if (p[0] + pad > x1) { x1 = p[0] + pad; }
          if (p[1] + pad > y1) { y1 = p[1] + pad; }
        });
      });
      return { x0: x0, x1: x1, y1: y1 };
    });
    var scrub = $("scrub");
    scrub.max = String(scene.times.length - 1);
    renderCaption();
    $("same-scale").disabled = scene.user_row === null;
    $("closeup").checked = state.closeup;
    if (autoplay) {
      state.simTime = 0; state.held = 0; play();
    } else {
      pause();
      state.simTime = scene.t_max;   // still picture: every animal landed
    }
    layoutAndDraw();
  }

  function frameIndex() {
    var n = state.scene.times.length;
    var i = Math.floor(state.simTime / state.scene.t_max * (n - 1) + 1e-9);
    return Math.max(0, Math.min(n - 1, i));
  }

  function lanes() {
    var out = [];
    ["reference", "user"].forEach(function (who) {
      var actors = [], x0 = 0, x1 = 0, y1 = 0;
      DRAW_ORDER.forEach(function (key) {
        state.scene.actors.forEach(function (a, idx) {
          if (a.who === who && a.model === key && state.visible[key]) {
            actors.push(a);
            var b = state.boxes[idx];
            x0 = Math.min(x0, b.x0); x1 = Math.max(x1, b.x1); y1 = Math.max(y1, b.y1);
          }
        });
      });
      if (!actors.length) { return; }
      var span = x1 - x0;
      out.push({ who: who, closeup: false, actors: actors, x0: x0 - 0.04 * span, x1: x1 + 0.06 * span, y1: y1 * 1.06 });
    });
    // Close-up lane, on its own scale: the reference lemur's force-limited leap alone. It is
    // shown only when that leap shares its lane with a longer one and would otherwise be tiny.
    if (state.closeup && state.visible.force_limited && (state.visible.A || state.visible.B)) {
      state.scene.actors.forEach(function (a, idx) {
        if (a.who !== "reference" || a.model !== "force_limited") { return; }
        var b = state.boxes[idx], span = b.x1 - b.x0;
        out.unshift({ who: "reference", closeup: true, actors: [a], x0: b.x0 - 0.06 * span, x1: b.x1 + 0.10 * span, y1: b.y1 * 1.06 });
      });
    }
    return out;
  }

  var LEFT = 18, RIGHT = 18, LANE_TOP = 34, LANE_BOTTOM = 96, MAX_FIG_H = 380, CLOSEUP_FIG_H = 300;
  var layout = null;

  function layoutAndDraw() {
    if (!state.scene) { return; }
    var canvas = $("leap");
    var width = Math.max(320, $("stage").clientWidth);
    var ls = lanes();
    var shared = ls.filter(function (l) { return !l.closeup; });   // the close-up always keeps its own scale
    if (state.sameScale && shared.length > 1) {
      var x0 = Math.min(shared[0].x0, shared[1].x0), x1 = Math.max(shared[0].x1, shared[1].x1);
      shared.forEach(function (l) { l.x0 = x0; l.x1 = x1; });
    }
    ls.forEach(function (l) {
      var maxH = l.closeup ? CLOSEUP_FIG_H : MAX_FIG_H;
      l.scale = (width - LEFT - RIGHT) / (l.x1 - l.x0);
      if (l.y1 * l.scale > maxH) { l.scale = maxH / l.y1; }
    });
    if (state.sameScale && shared.length > 1) {
      var s = Math.min(shared[0].scale, shared[1].scale);
      shared.forEach(function (l) { l.scale = s; });
    }
    var y = 0;
    ls.forEach(function (l) {
      l.top = y;
      l.ground = y + LANE_TOP + Math.max(60, l.y1 * l.scale);
      y = l.ground + LANE_BOTTOM;
    });
    var height = Math.max(200, Math.ceil(y));
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    canvas.style.height = height + "px";
    layout = { lanes: ls, width: width, height: height, dpr: dpr };
    draw();
  }

  function niceStep(scale) {
    var steps = [0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50];
    for (var i = 0; i < steps.length; i++) { if (steps[i] * scale >= 58) { return steps[i]; } }
    return 100;
  }

  function path(ctx, lane, pts) {
    ctx.beginPath();
    pts.forEach(function (p, j) {
      var X = LEFT + (p[0] - lane.x0) * lane.scale, Y = lane.ground - p[1] * lane.scale;
      if (j === 0) { ctx.moveTo(X, Y); } else { ctx.lineTo(X, Y); }
    });
  }

  function drawActor(ctx, lane, a, i) {
    var P = a.points, s = lane.scale, unit = a.L_m * s;
    var at = function (name) { return P[name][i]; };
    ctx.lineCap = "round"; ctx.lineJoin = "round";
    ctx.strokeStyle = a.colour; ctx.fillStyle = a.colour;

    // path of the hip so far
    ctx.save();
    ctx.globalAlpha = 0.55; ctx.lineWidth = 1.5; ctx.setLineDash([5, 4]);
    path(ctx, lane, P.hip.slice(0, i + 1)); ctx.stroke();
    ctx.restore();

    ctx.globalAlpha = 0.92;
    var tailW = Math.max(1.5, 0.07 * unit);
    ctx.lineWidth = tailW;
    path(ctx, lane, [at("hip"), at("tail_mid"), at("tail_tip")]); ctx.stroke();
    if (lane.who === "reference" && tailW >= 2.5) {      // rings on the ring-tailed lemur's tail: decoration only
      ctx.save();
      ctx.strokeStyle = INK; ctx.lineCap = "butt"; ctx.setLineDash([tailW * 0.9, tailW * 1.3]);
      path(ctx, lane, [at("tail_mid"), at("tail_tip")]); ctx.stroke();
      ctx.restore();
    }
    ctx.lineWidth = Math.max(2.5, 0.16 * unit);
    path(ctx, lane, [at("hip"), at("shoulder")]); ctx.stroke();
    ctx.lineWidth = Math.max(1.5, 0.07 * unit);
    path(ctx, lane, [at("shoulder"), at("hand")]); ctx.stroke();
    ctx.lineWidth = Math.max(2, 0.09 * unit);
    path(ctx, lane, [at("hip"), at("knee"), at("ankle"), at("toe")]); ctx.stroke();
    var h = at("head");
    ctx.beginPath();
    ctx.arc(LEFT + (h[0] - lane.x0) * s, lane.ground - h[1] * s, Math.max(2.5, a.head_radius_m * s), 0, 2 * Math.PI);
    ctx.fill();
    if (unit > 60) {                                      // joints, when there is room to see them
      ctx.fillStyle = cssVar("--canvas-bg", "#fffdf8");
      ["knee", "ankle", "hip"].forEach(function (name) {
        var p = at(name);
        ctx.beginPath();
        ctx.arc(LEFT + (p[0] - lane.x0) * s, lane.ground - p[1] * s, Math.max(1.5, 0.028 * unit), 0, 2 * Math.PI);
        ctx.fill();
      });
    }
    ctx.globalAlpha = 1;
  }

  function draw() {
    if (!layout || !state.scene) { return; }
    var canvas = $("leap"), ctx = canvas.getContext("2d");
    var scene = state.scene, i = frameIndex(), now = scene.times[i];
    var ground = cssVar("--canvas-ground", "#7d7768"), band = cssVar("--canvas-band", "#d9d2c0");
    ctx.setTransform(layout.dpr, 0, 0, layout.dpr, 0, 0);
    ctx.fillStyle = cssVar("--canvas-bg", "#fffdf8");
    ctx.fillRect(0, 0, layout.width, layout.height);
    ctx.textBaseline = "alphabetic";

    layout.lanes.forEach(function (lane, laneNo) {
      var s = lane.scale, X = function (x) { return LEFT + (x - lane.x0) * s; };
      var ref = state.reference;
      if (laneNo > 0) {
        ctx.strokeStyle = band; ctx.lineWidth = 1; ctx.setLineDash([]);
        ctx.beginPath(); ctx.moveTo(0, lane.top + 0.5); ctx.lineTo(layout.width, lane.top + 0.5); ctx.stroke();
      }
      // lane title
      ctx.fillStyle = INK; ctx.font = "600 14px system-ui, sans-serif"; ctx.textAlign = "left";
      var title = lane.closeup
        ? "Close-up (own scale): the force-limited leap of the reference lemur. Stick diagram, not a realistic body."
        : lane.who === "reference"
        ? "Reference lemur: " + ref.animal.common_name + " " + ref.animal.name + " (one measured animal)"
        : "Your animal: " + clip(lane.actors[0].name, 60);
      ctx.fillText(title, LEFT, lane.top + 22);

      // ground and distance marks (metres from the hip position at take-off)
      ctx.strokeStyle = ground; ctx.lineWidth = 2; ctx.setLineDash([]);
      ctx.beginPath(); ctx.moveTo(0, lane.ground); ctx.lineTo(layout.width, lane.ground); ctx.stroke();
      var step = niceStep(s), digits = step < 0.1 ? 2 : (step < 1 ? 1 : 0);
      ctx.font = "12px system-ui, sans-serif"; ctx.fillStyle = MUTED; ctx.textAlign = "center"; ctx.lineWidth = 1;
      for (var k = Math.ceil(lane.x0 / step); k * step <= lane.x1; k++) {
        var x = X(k * step);
        ctx.beginPath(); ctx.moveTo(x, lane.ground); ctx.lineTo(x, lane.ground + 6); ctx.stroke();
        if (x > 24 && x < layout.width - 24) {
          ctx.fillText((k * step).toFixed(digits) + (k === 0 ? "" : " m"), x, lane.ground + 19);
        }
      }

      var labelTop = lane.ground + 38;
      if (lane.who === "reference") {
        var pub = ref.published_range;
        var bx0 = X(pub.min_m), bx1 = Math.min(X(pub.max_m), layout.width);
        ctx.fillStyle = band;
        ctx.fillRect(bx0, lane.ground + 26, Math.max(2, bx1 - bx0), 7);
        ctx.fillStyle = MUTED; ctx.font = "12px system-ui, sans-serif";
        var note = "published lab running jumps, " + pub.min_m + " to " + pub.max_m + " m (not maxima)";
        var noteW = ctx.measureText(note).width;
        ctx.textAlign = "left";
        ctx.fillText(note, Math.max(4, Math.min(bx0, layout.width - noteW - 6)), lane.ground + 46);
        labelTop = lane.ground + 62;
      }

      lane.actors.forEach(function (a) { drawActor(ctx, lane, a, i); });

      // landing marks appear when each leap has landed
      ctx.font = "600 12.5px system-ui, sans-serif";
      MODEL_ORDER.forEach(function (key, level) {
        lane.actors.forEach(function (a) {
          if (a.model !== key || now < a.landing_s - 1e-4) { return; }
          var x = X(a.range_m), y = labelTop + level * 14;
          ctx.strokeStyle = a.colour; ctx.fillStyle = a.colour; ctx.lineWidth = 1.5; ctx.setLineDash([]);
          ctx.beginPath(); ctx.moveTo(x, lane.ground - 7); ctx.lineTo(x, lane.ground + 7); ctx.stroke();
          var text = shortLabel(key) + " " + a.range_m.toFixed(2) + " m";
          var w = ctx.measureText(text).width;
          ctx.textAlign = "left";
          ctx.fillText(text, Math.max(4, Math.min(x - w / 2, layout.width - w - 4)), y);
        });
      });
    });

    // clock
    ctx.font = "600 13px ui-monospace, Menlo, monospace"; ctx.fillStyle = INK; ctx.textAlign = "right";
    var clock = "t = " + now.toFixed(3) + " s";
    ctx.fillText(clock + "   shown at " + state.speed + "x", layout.width - RIGHT, 22);
    $("clock").textContent = clock;
    $("scrub").value = String(i);
    $("scrub").setAttribute("aria-valuetext", now.toFixed(3) + " seconds");
  }

  // ---------- playback ----------
  function tick(ts) {
    if (!state.playing) { return; }
    var dt = state.lastTick === null ? 0 : Math.min(0.1, (ts - state.lastTick) / 1000);
    state.lastTick = ts;
    if (state.simTime >= state.scene.t_max) {
      state.held += dt;
      if (state.held >= HOLD_S) { pause(); draw(); return; }
    } else {
      state.simTime = Math.min(state.scene.t_max, state.simTime + dt * state.speed);
    }
    draw();
    window.requestAnimationFrame(tick);
  }
  function play() {
    if (!state.scene) { return; }
    if (state.simTime >= state.scene.t_max) { state.simTime = 0; }
    state.held = 0; state.lastTick = null;
    if (!state.playing) { state.playing = true; window.requestAnimationFrame(tick); }
    $("play").textContent = "Pause";
  }
  function pause() {
    state.playing = false;
    $("play").textContent = "Play";
  }

  // ---------- results table and bar chart ----------
  var MODEL_COLS = [
    ["k", "push force", "body wts", 1],
    ["best_angle_deg", "angle", "deg", 1],
    ["takeoff_speed_ms", "take-off", "m/s", 2],
    ["max_range_m", "leap", "m", 2],
    ["max_vertical_rise_m", "straight up", "m", 2]
  ];

  function renderResults() {
    var section = $("results"), res = state.result;
    if (!res) { section.hidden = true; return; }
    section.hidden = false;
    $("results-sub").textContent = res.n_rows + (res.n_rows === 1 ? " animal" : " animals") + " at c = " + fmt(res.c, 2) +
      " (assumption). Models A and B use " + fmt(res.k_anchor, 1) + " body weights from the bushbaby calibration; force-limited uses " +
      fmt(res.k_force_limit, 1) + ". Press Play on a row to draw that animal below the reference lemur.";

    var table = $("table");
    clear(table);
    var top = el("tr");
    top.appendChild(el("th", { attrs: { colspan: 7 }, text: "" }));
    MODEL_ORDER.forEach(function (key) {
      var th = el("th", { cls: "group", attrs: { colspan: MODEL_COLS.length, scope: "colgroup" }, text: state.meta.model_labels[key] });
      th.style.borderTopColor = colour(key);
      top.appendChild(th);
    });
    top.appendChild(el("th", { text: "" }));
    var head = el("tr");
    [["", ""], ["row", ""], ["name", ""], ["mass", "kg"], ["leg L", "mm"], ["L / mass^⅓", "m/kg^⅓"], ["push distance d", "m"]]
      .forEach(function (h, j) {
        var th = el("th", { cls: j === 2 ? "left" : "", attrs: { scope: "col" }, text: h[0] });
        if (h[1]) { th.appendChild(el("small", { text: h[1] })); }
        if (j === 0) { th.appendChild(el("span", { cls: "visually-hidden", text: "animate" })); }
        head.appendChild(th);
      });
    MODEL_ORDER.forEach(function () {
      MODEL_COLS.forEach(function (c, j) {
        var th = el("th", { cls: j === 0 ? "group-start" : "", attrs: { scope: "col" }, text: c[1] });
        th.appendChild(el("small", { text: c[2] }));
        head.appendChild(th);
      });
    });
    head.appendChild(el("th", { cls: "left", attrs: { scope: "col" }, text: "flags" }));
    table.appendChild(el("thead", {}, [top, head]));

    var body = el("tbody");
    var warnings = $("row-warnings");
    clear(warnings);
    var ref = res.reference;
    var lines = res.rows.map(function (r) { return { r: r, isRef: false }; });
    lines.push({ isRef: true, r: {
      row: "", name: "Reference: " + ref.animal.name, mass_kg: ref.animal.mass_kg, L_m: ref.animal.L_m,
      rel_leg_length: ref.animal.rel_leg_length, d_m: ref.models.A.d_m, models: ref.models, warnings: [],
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
        if (!r.drawable) { b.disabled = true; b.title = "This leg cannot be drawn folded; the numbers are still valid."; }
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
      MODEL_ORDER.forEach(function (key) {
        MODEL_COLS.forEach(function (c, j) {
          tr.appendChild(el("td", { cls: "num" + (j === 0 ? " group-start" : ""), text: fmt(r.models[key][c[0]], c[3]) }));
        });
      });
      var flags = [];
      if (r.segments_assumed) { flags.push("segments assumed"); }
      ["A", "B"].forEach(function (key) {
        if (r.models[key].k_le_12 === false) { flags.push("Model " + key + " force not believable"); }
      });
      if (!line.isRef && !r.drawable) { flags.push("cannot be drawn"); }
      if (line.isRef) { flags.push("one measured animal"); }
      tr.appendChild(el("td", { cls: "flags", text: flags.join("; ") }));
      body.appendChild(tr);
      (r.warnings || []).forEach(function (w) {
        warnings.appendChild(el("li", { text: "Row " + r.row + " (" + r.name + "): " + w }));
      });
    });
    table.appendChild(body);
    drawBars();
  }

  function drawBars() {
    var res = state.result;
    if (!res) { return; }
    var canvas = $("bars"), ctx = canvas.getContext("2d");
    var width = Math.max(320, canvas.parentNode.clientWidth);
    var ref = res.reference;
    var groups = [{ name: "Reference: " + ref.animal.name, models: ref.models, isRef: true }];
    res.rows.slice(0, MAX_BAR_GROUPS).forEach(function (r) { groups.push({ name: r.name, models: r.models, isRef: false }); });
    $("bars-hint").textContent = "Horizontal leap distance in metres, one bar per model. The grey band on the reference row is the published lab range (" +
      ref.published_range.min_m + " to " + ref.published_range.max_m + " m, running jumps, not maxima)." +
      (res.rows.length > MAX_BAR_GROUPS ? " Showing the first " + MAX_BAR_GROUPS + " of " + res.rows.length + " animals; the table has all of them." : "");

    var labelW = Math.min(210, Math.max(120, width * 0.22)), right = 86, topPad = 10, barH = 10, gap = 3, groupGap = 14;
    var groupH = MODEL_ORDER.length * (barH + gap) - gap + groupGap;
    var height = topPad + groups.length * groupH + 34;
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    canvas.style.height = height + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = cssVar("--canvas-bg", "#fffdf8");
    ctx.fillRect(0, 0, width, height);

    var top = 0;
    groups.forEach(function (g) { MODEL_ORDER.forEach(function (k) { top = Math.max(top, g.models[k].max_range_m); }); });
    top = Math.max(top, ref.published_range.max_m);
    var plotW = width - labelW - right, scale = plotW / top;
    var step = niceStep(scale), digits = step < 0.1 ? 2 : (step < 1 ? 1 : 0);
    var axisY = topPad + groups.length * groupH - groupGap / 2;

    ctx.font = "12px system-ui, sans-serif"; ctx.textBaseline = "alphabetic";
    for (var k = 0; k * step <= top + 1e-9; k++) {
      var x = labelW + k * step * scale;
      ctx.strokeStyle = cssVar("--canvas-band", "#d9d2c0"); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x + 0.5, topPad - 4); ctx.lineTo(x + 0.5, axisY + 5); ctx.stroke();
      ctx.fillStyle = MUTED; ctx.textAlign = "center";
      ctx.fillText((k * step).toFixed(digits) + " m", x, axisY + 20);
    }
    groups.forEach(function (g, gi) {
      var y0 = topPad + gi * groupH;
      if (g.isRef) {
        ctx.fillStyle = cssVar("--canvas-band", "#d9d2c0");
        ctx.fillRect(labelW + ref.published_range.min_m * scale, y0 - 3,
          (ref.published_range.max_m - ref.published_range.min_m) * scale, groupH - groupGap + 6);
      }
      ctx.fillStyle = INK; ctx.textAlign = "right"; ctx.font = (g.isRef ? "600 " : "") + "12.5px system-ui, sans-serif";
      var label = g.name;
      while (label.length > 4 && ctx.measureText(label).width > labelW - 14) { label = clip(label, label.length - 1); }
      ctx.fillText(label, labelW - 10, y0 + (groupH - groupGap) / 2 + 4);
      MODEL_ORDER.forEach(function (key, mi) {
        var v = g.models[key].max_range_m, y = y0 + mi * (barH + gap);
        ctx.fillStyle = colour(key);
        ctx.fillRect(labelW, y, Math.max(1, v * scale), barH);
        ctx.fillStyle = INK; ctx.textAlign = "left"; ctx.font = "11.5px ui-monospace, Menlo, monospace";
        ctx.fillText(v.toFixed(2) + " m", labelW + v * scale + 6, y + barH - 1);
      });
    });
    ctx.strokeStyle = cssVar("--canvas-ground", "#7d7768"); ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(labelW, topPad - 4); ctx.lineTo(labelW, axisY + 5); ctx.stroke();
  }

  function playRow(row) {
    state.framesRow = row;
    analyse(true).then(function (ok) {
      if (ok) {
        state.simTime = 0; play();
        $("sim-title").scrollIntoView({ behavior: reduceMotion.matches ? "auto" : "smooth", block: "start" });
      }
    });
  }

  // ---------- inputs ----------
  function useFile(file) {
    if (!file) { return; }
    var lim = state.meta ? state.meta.limits : null;
    if (lim && file.size > lim.max_body_bytes) {
      showErrors({ problems: [{ message: "The file is larger than the limit of " + Math.round(lim.max_body_bytes / (1024 * 1024)) + " MB." }] });
      return;
    }
    // a file that cannot be used must not throw away the table that is already on the page
    var before = state.source, beforeRow = state.framesRow;
    state.source = { kind: "file", file: file };
    state.framesRow = null;
    analyse(true).then(function (ok) {
      if (!ok && state.source && state.source.file === file) { state.source = before; state.framesRow = beforeRow; }
    });
  }

  function manualRow() {
    var row = {};
    [["m-name", "name"], ["m-mass", "mass_kg"], ["m-l1", "L1_mm"], ["m-l2", "L2_mm"], ["m-l3", "L3_mm"], ["m-total", "leg_length_mm"]]
      .forEach(function (pair) {
        var v = $(pair[0]).value.trim();
        if (v !== "") { row[pair[1]] = v; }
      });
    return row;
  }

  function wire() {
    $("play").addEventListener("click", function () { if (state.playing) { pause(); } else { play(); } });
    $("restart").addEventListener("click", function () { if (state.scene) { state.simTime = 0; play(); } });
    $("scrub").addEventListener("input", function () {
      if (!state.scene) { return; }
      pause();
      state.simTime = state.scene.times[parseInt($("scrub").value, 10)];
      draw();
    });
    document.querySelectorAll('input[name="speed"]').forEach(function (radio) {
      radio.addEventListener("change", function () { if (radio.checked) { state.speed = parseFloat(radio.value); draw(); } });
    });
    $("same-scale").addEventListener("change", function () { state.sameScale = $("same-scale").checked; layoutAndDraw(); });
    $("closeup").addEventListener("change", function () { state.closeup = $("closeup").checked; layoutAndDraw(); });

    $("crouch").addEventListener("input", function () { $("crouch-out").textContent = currentC(); });
    $("crouch").addEventListener("change", function () { analyse(false); });

    $("file").addEventListener("change", function () { useFile($("file").files[0]); $("file").value = ""; });
    var drop = $("drop");
    ["dragenter", "dragover"].forEach(function (name) {
      drop.addEventListener(name, function (e) { e.preventDefault(); drop.classList.add("over"); });
    });
    ["dragleave", "drop"].forEach(function (name) {
      drop.addEventListener(name, function () { drop.classList.remove("over"); });
    });
    drop.addEventListener("drop", function (e) {
      e.preventDefault();
      if (e.dataTransfer && e.dataTransfer.files.length) { useFile(e.dataTransfer.files[0]); }
    });
    // a file dropped beside the box must not make the browser leave the page
    ["dragover", "drop"].forEach(function (name) { window.addEventListener(name, function (e) { e.preventDefault(); }); });

    $("manual").addEventListener("submit", function (e) {
      e.preventDefault();
      var row = manualRow();
      var before = state.source, rows = state.manualRows.concat([row]);
      state.source = { kind: "rows", rows: rows };
      state.framesRow = rows.length;
      analyse(true).then(function (ok) {
        if (ok) {
          state.manualRows = rows;
          ["m-name", "m-mass", "m-l1", "m-l2", "m-l3", "m-total"].forEach(function (id) { $(id).value = ""; });
        } else {
          state.source = before;
          state.framesRow = null;
        }
      });
    });
    $("clear").addEventListener("click", function () {
      state.source = null; state.manualRows = []; state.framesRow = null;
      hideErrors();
      loadReference();
    });

    $("download").addEventListener("click", function () {
      if (!state.result) { return; }
      var blob = new Blob([state.result.results_csv], { type: "text/csv" });
      var url = URL.createObjectURL(blob);
      var a = el("a", { attrs: { href: url, download: "leap_results.csv" } });
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    });

    var resizeTimer = null;
    window.addEventListener("resize", function () {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(function () { layoutAndDraw(); drawBars(); }, 80);
    });
  }

  wire();
  loadReference();
})();
