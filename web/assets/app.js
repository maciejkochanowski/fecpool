/* The page: forms, the argument list of the command line, the engine client and the output.
   Every number shown comes from the fecpool package (fecpool.cli.run); this file only
   builds the arguments and formats the returned record. */
(function () {
  "use strict";

  const C = window.FECPOOL_CONFIG;
  const TOOLS = ["plan", "check", "negative", "farm", "targets"];
  const SVG = "http://www.w3.org/2000/svg";
  const $ = function (id) { return document.getElementById(id); };

  let worker = null;
  let ready = false;
  let busy = false;
  let nextId = 1;
  const pending = new Map();
  let profileText = null;
  let tool = "plan";

  class InputError extends Error {
    constructor(field, message) { super(message); this.field = field; }
  }

  // ------------------------------------------------------------------ engine
  function setEngine(state, text) {
    document.body.dataset.engine = state;
    $("engine").textContent = text;
  }

  function startEngine() {
    const params = new URLSearchParams(location.search);
    try {
      worker = new Worker("assets/worker.js", { type: "module" });
    } catch (e) {
      setEngine("failed", "This browser cannot start the Python engine (module workers are needed).");
      return;
    }
    worker.onmessage = function (event) {
      const m = event.data;
      if (m.type === "status") {
        if (m.ready) {
          ready = true;
          const v = m.versions;
          setEngine("ready", "Ready: fecpool " + v.fecpool + " with mcmaster-epg " + v.mcmaster_epg + ".");
          $("versions").textContent = "fecpool " + v.fecpool + ", mcmaster-epg " + v.mcmaster_epg +
            ", Python " + v.python + ", NumPy " + v.numpy + ", SciPy " + v.scipy + ", Pyodide " + v.pyodide + ".";
          $("cite-version").textContent = v.fecpool;
          updateRunButton();
          if (tool === "targets") run();
        } else {
          setEngine("loading", m.text);
        }
      } else if (m.type === "fatal") {
        setEngine("failed", "The Python engine could not start: " + m.message +
                  " Reload the page; if it fails again, use the command line.");
      } else if (m.type === "result") {
        const resolve = pending.get(m.id);
        pending.delete(m.id);
        if (resolve) resolve(m.result);
      }
    };
    worker.onerror = function (e) {
      setEngine("failed", "The Python engine stopped: " + (e.message || "unknown error") + ".");
    };
    worker.postMessage({ type: "init", config: C, pyodideBase: params.get("pyodide") });
  }

  function call(argv, profile) {
    return new Promise(function (resolve) {
      const id = nextId++;
      pending.set(id, resolve);
      worker.postMessage({ type: "run", id: id, argv: argv, profile: profile });
    });
  }

  // ------------------------------------------------------------------ inputs
  function raw(id) { return $(id).value.trim().replace(",", "."); }

  function number(id, what) {
    const text = raw(id);
    const value = Number(text);
    if (text === "" || !isFinite(value)) throw new InputError(id, "Enter " + what + ".");
    return text;
  }

  function count(id, what) {
    const text = raw(id);
    if (!/^[0-9]+$/.test(text) || Number(text) < 1) throw new InputError(id, "Enter " + what + " (a whole number, 1 or more).");
    return String(Number(text));
  }

  function optionalCount(id) {
    return raw(id) === "" ? null : count(id, "the number of animals in the group, or leave it empty");
  }

  function fraction(id, what) {
    const value = Number(number(id, what));
    return String(Number((value / 100).toPrecision(12)));
  }

  function source() { return document.querySelector("input[name=source]:checked").value; }

  function methodArgs(perParasite) {
    const variant = $("variant").value;
    const args = [];
    if (!perParasite && source() === "file") {
      if (profileText === null) throw new InputError("profile-file", "Choose a profile file.");
      return { args: ["--profile", "profile.json"], profile: profileText };
    }
    if (variant === "other") args.push("--multiplier", number("multiplier", "the multiplication factor"));
    else args.push("--variant", variant);
    if (perParasite) return { args: args, profile: null };
    if (source() === "builtin") {
      if (variant === "other") throw new InputError("variant", "A validated profile needs one of Raynaud's readings.");
      args.push("--species", $("species").value, "--matrix", $("matrix").value);
    } else if (source() === "manual") {
      const given = ["recovery", "k", "recovery-low", "recovery-high", "k-low", "k-high"].filter(function (id) { return raw(id) !== ""; });
      if (!given.length) throw new InputError("recovery", "Enter the recovery, the dispersion k or both.");
      if (raw("recovery") !== "") args.push("--recovery", number("recovery", "the recovery"));
      if (raw("k") !== "") args.push("--k", number("k", "k"));
      [["recovery", "--recovery-ci"], ["k", "--k-ci"]].forEach(function (pair) {
        const lo = pair[0] + "-low";
        const hi = pair[0] + "-high";
        if (raw(lo) === "" && raw(hi) === "") return;
        const high = raw(hi).toLowerCase() === "inf" ? "inf" : number(hi, "the upper limit");
        args.push(pair[1], number(lo, "the lower limit"), high);
      });
    }
    return { args: args, profile: null };
  }

  function buildRequest(t) {
    if (t === "targets") return { argv: ["targets"], profile: null };
    const own = [];
    if (t === "plan") {
      const sizes = $("plan-sizes").value.trim().split(/[\s,;]+/).filter(Boolean);
      if (!sizes.length || sizes.some(function (s) { return !/^[0-9]+$/.test(s) || Number(s) < 1; })) {
        throw new InputError("plan-sizes", "Enter whole numbers of animals per pool, separated by spaces.");
      }
      own.push("--pool-size");
      sizes.forEach(function (s) { own.push(String(Number(s))); });
      const group = optionalCount("plan-group");
      if (group) own.push("--group-size", group);
    } else if (t === "check" || t === "negative") {
      own.push("--pools", count(t + "-pools", "the number of pools"),
               "--pool-size", count(t + "-size", "the number of animals per pool"));
      const group = optionalCount(t + "-group");
      if (group) own.push("--group-size", group);
    } else if (t === "farm") {
      own.push("--pool-size", count("farm-size", "the number of animals per pool"));
    }
    const aim = [];
    if (t !== "negative") aim.push("--prevalence", fraction("prevalence", "the share of animals"));
    aim.push("--threshold", number("threshold", "the EPG threshold"));
    aim.push("--conf", fraction("conf", "the probability"));
    const method = methodArgs(t === "farm");
    return { argv: [t].concat(own, aim, method.args), profile: method.profile };
  }

  function clearErrors() {
    document.querySelectorAll(".field.error").forEach(function (f) { f.classList.remove("error"); });
    document.querySelectorAll(".field-error").forEach(function (e) { e.remove(); });
  }

  function showFieldError(err) {
    const input = $(err.field);
    const field = input ? input.closest(".field") : null;
    if (!field) { $("status").textContent = err.message; return; }
    field.classList.add("error");
    const p = document.createElement("p");
    p.className = "field-error";
    p.textContent = err.message;
    field.appendChild(p);
    input.focus();
  }

  // ------------------------------------------------------------------ formatting
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(function (kv) {
      if (kv[0] === "text") node.textContent = kv[1];
      else if (kv[0] === "html") node.innerHTML = kv[1];
      else node.setAttribute(kv[0], kv[1]);
    });
    (children || []).forEach(function (c) { if (c) node.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return node;
  }

  function p3(x) { return x === null || x === undefined ? "-" : x.toFixed(3); }
  function pct(x) {
    const v = 100 * x;
    return (v >= 10 ? v.toFixed(1) : v.toPrecision(2)).replace(/\.0$/, "") + "%";
  }
  function g(x) { return Number(x).toLocaleString("en-GB", { maximumFractionDigits: 4 }); }

  function table(head, rows, numeric) {
    const thead = el("thead", {}, [el("tr", {}, head.map(function (h, i) {
      const cls = numeric && numeric[i] ? "num" : "";
      return h instanceof Node ? el("th", { class: cls }, [h]) : el("th", { text: h, class: cls });
    }))]);
    const tbody = el("tbody", {}, rows.map(function (r) {
      return el("tr", {}, r.map(function (cell, i) {
        if (cell instanceof Node) return el("td", { class: numeric && numeric[i] ? "num" : "" }, [cell]);
        return el("td", { text: cell, class: numeric && numeric[i] ? "num" : "" });
      }));
    }));
    return el("div", { class: "tablewrap" }, [el("table", {}, [thead, tbody])]);
  }

  function condition(r) {
    return "if at least " + pct(r.prevalence) + " of the animals excrete " + g(r.threshold) + " EPG or more";
  }

  function groupText(r) {
    return r.group_size ? "Pools drawn without replacement from a group of " + r.group_size + " animals." : "";
  }

  function italicise(name) {
    // genus and species names in italics; "spp." and "coccidia" stay upright
    const m = /^([A-Z][a-z]+)( [a-z]+\.?)?$/.exec(name);
    if (!m || name === "coccidia") return document.createTextNode(name);
    if (m[2] === " spp.") return el("span", {}, [el("i", { text: m[1] }), " spp."]);
    return el("i", { text: name });
  }

  // ------------------------------------------------------------------ charts
  function svg(tag, attrs, text) {
    const node = document.createElementNS(SVG, tag);
    Object.entries(attrs || {}).forEach(function (kv) { node.setAttribute(kv[0], kv[1]); });
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function showTip(target, text, event) {
    const tip = $("tip");
    tip.textContent = text;
    tip.hidden = false;
    let x;
    let y;
    if (event && event.clientX !== undefined) { x = event.clientX; y = event.clientY; }
    else { const b = target.getBoundingClientRect(); x = b.left + b.width / 2; y = b.top; }
    const w = tip.offsetWidth;
    const h = tip.offsetHeight;
    tip.style.left = Math.min(window.innerWidth - w - 8, Math.max(8, x + 12)) + "px";
    tip.style.top = Math.max(8, y - h - 12) + "px";
  }

  function hideTip() { $("tip").hidden = true; }

  function addHit(group, attrs, text) {
    const hit = svg("rect", Object.assign({ class: "hit", tabindex: "0", "aria-label": text }, attrs));
    hit.addEventListener("mousemove", function (e) { hit.classList.add("active"); showTip(hit, text, e); });
    hit.addEventListener("mouseleave", function () { hit.classList.remove("active"); hideTip(); });
    hit.addEventListener("focus", function () { showTip(hit, text); });
    hit.addEventListener("blur", hideTip);
    group.appendChild(hit);
  }

  function frame(n, yMax, yTicks, yFormat, xLabels, xTitle) {
    const W = 340;
    const H = 230;
    const m = { l: 42, r: 12, t: 16, b: 42 };
    const pw = W - m.l - m.r;
    const ph = H - m.t - m.b;
    const root = svg("svg", { viewBox: "0 0 " + W + " " + H, class: "chart", role: "img" });
    const band = pw / n;
    const x = function (i) { return m.l + band * (i + 0.5); };
    const y = function (v) { return m.t + ph - (v / yMax) * ph; };
    yTicks.forEach(function (v) {
      root.appendChild(svg("line", { class: v === 0 ? "axis" : "grid", x1: m.l, x2: W - m.r, y1: y(v), y2: y(v) }));
      root.appendChild(svg("text", { x: m.l - 6, y: y(v) + 4, "text-anchor": "end" }, yFormat(v)));
    });
    xLabels.forEach(function (label, i) {
      root.appendChild(svg("text", { x: x(i), y: H - m.b + 16, "text-anchor": "middle" }, label));
    });
    root.appendChild(svg("text", { x: m.l + pw / 2, y: H - 6, "text-anchor": "middle" }, xTitle));
    return { root: root, x: x, y: y, band: band, m: m, W: W, H: H, ph: ph };
  }

  function niceTicks(max) {
    const steps = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000];
    const step = steps.find(function (s) { return max / s <= 5; }) || Math.ceil(max / 5);
    const top = Math.max(step, Math.ceil(max / step) * step);
    const ticks = [];
    for (let v = 0; v <= top + 1e-9; v += step) ticks.push(v);
    return { top: top, ticks: ticks };
  }

  function chartOnePool(r) {
    const rows = r.rows;
    const f = frame(rows.length, 1, [0, 0.25, 0.5, 0.75, 1], function (v) { return v === 0 ? "0" : String(v); },
                    rows.map(function (row) { return String(row.pool_size); }), "Animals per pool");
    const root = f.root;
    // reference: one pool of very many animals
    const yc = f.y(r.ceiling);
    const pts = rows.map(function (row, i) { return [f.x(i), f.y(row.pool_detection)]; });
    root.appendChild(svg("line", { class: "ref", x1: f.m.l, x2: f.W - f.m.r, y1: yc, y2: yc }));
    // the reference label sits above the line at the left, or below it when a point is in the way
    const labelEnd = f.m.l + 4 + 128;
    const blocked = pts.some(function (p) { return p[0] < labelEnd + 6 && p[1] > yc - 20 && p[1] < yc + 2; });
    root.appendChild(svg("text", { x: f.m.l + 4, y: blocked ? yc + 14 : yc - 5 }, "Very large pools: " + p3(r.ceiling)));
    if (pts.length > 1) root.appendChild(svg("polyline", { class: "line", points: pts.map(function (p) { return p.join(","); }).join(" ") }));
    pts.forEach(function (p) { root.appendChild(svg("circle", { class: "dot", cx: p[0], cy: p[1], r: 4.5 })); });
    const last = rows.length - 1;
    // the end label goes above the point unless that would cross the reference line
    const pe = pts[last];
    const below = pe[1] > yc && pe[1] - 9 - 11 < yc + 3;
    root.appendChild(svg("text", { class: "value", x: pe[0], y: below ? pe[1] + 18 : pe[1] - 9, "text-anchor": "middle" },
                         p3(rows[last].pool_detection)));
    rows.forEach(function (row, i) {
      addHit(root, { x: f.x(i) - f.band / 2, y: f.m.t, width: f.band, height: f.ph },
             "Pools of " + row.pool_size + ": one pool is positive with probability at least " + p3(row.pool_detection) + ".");
    });
    root.setAttribute("aria-label", "Probability that one pool is positive, by animals per pool: " +
      rows.map(function (row) { return row.pool_size + " animals " + p3(row.pool_detection); }).join("; ") +
      ". Upper limit for very large pools " + p3(r.ceiling) + ".");
    return el("figure", {}, [el("figcaption", { text: "One pool positive" }),
      el("p", { class: "sub", text: "Probability, at least; the line marks the limit that larger pools approach" }), root]);
  }

  function barPath(x, y0, y1, w) {
    const r = Math.min(4, (y0 - y1) / 2, w / 2);
    return "M" + (x - w / 2) + "," + y0 + "V" + (y1 + r) + "Q" + (x - w / 2) + "," + y1 + " " + (x - w / 2 + r) + "," + y1 +
      "H" + (x + w / 2 - r) + "Q" + (x + w / 2) + "," + y1 + " " + (x + w / 2) + "," + (y1 + r) + "V" + y0 + "Z";
  }

  function chartPools(r) {
    const rows = r.rows;
    const max = Math.max.apply(null, rows.map(function (row) { return row.pools || 0; }).concat([1]));
    const t = niceTicks(max * 1.12);
    const f = frame(rows.length, t.top, t.ticks, String, rows.map(function (row) { return String(row.pool_size); }), "Animals per pool");
    const root = f.root;
    const w = Math.min(24, f.band * 0.5);
    const y0 = f.y(0);
    rows.forEach(function (row, i) {
      const x = f.x(i);
      let text;
      if (row.pools === null) {
        root.appendChild(svg("text", { x: x, y: y0 - 18, "text-anchor": "middle" }, "not"));
        root.appendChild(svg("text", { x: x, y: y0 - 6, "text-anchor": "middle" }, "reachable"));
        text = "Pools of " + row.pool_size + ": the aim cannot be reached" + (r.group_size ? " within the group." : ".");
      } else {
        root.appendChild(svg("path", { class: "mark", d: barPath(x, y0, f.y(row.pools), w) }));
        root.appendChild(svg("text", { class: "value", x: x, y: f.y(row.pools) - 6, "text-anchor": "middle" }, String(row.pools)));
        text = "Pools of " + row.pool_size + ": " + row.pools + " pools, " + row.animals + " animals sampled, probability reached " + p3(row.detection) + ".";
      }
      addHit(root, { x: x - f.band / 2, y: f.m.t, width: f.band, height: f.ph }, text);
    });
    root.setAttribute("aria-label", "Pools needed, by animals per pool: " +
      rows.map(function (row) { return row.pool_size + " animals " + (row.pools === null ? "not reachable" : row.pools); }).join("; ") + ".");
    return el("figure", {}, [el("figcaption", { text: "Pools needed" }),
      el("p", { class: "sub", text: "Number of pooled samples to count" }), root]);
  }

  // ------------------------------------------------------------------ results
  function renderPlan(r) {
    const rows = r.rows.map(function (row) {
      const none = row.pools === null;
      return [String(row.pool_size), p3(row.pool_detection), none ? "not reachable" : String(row.pools),
              none ? "-" : String(row.animals), none ? "-" : p3(row.detection)];
    });
    const out = [
      el("p", { class: "headline", text: "Eggs found with probability " + g(r.conf) + " " + condition(r) + "." }),
      el("p", { class: "muted", text: ("Method: " + r.method + ". " + groupText(r)).trim() }),
      el("div", { class: "charts" }, [chartPools(r), chartOnePool(r)]),
      table(["Animals per pool", "One pool positive", "Pools needed", "Animals sampled", "Probability reached"], rows,
            [true, true, true, true, true]),
      el("p", { class: "muted", text: "Pooling saves counts, not animals. One pool of very many animals is positive with probability " +
        p3(r.ceiling) + " at most, because its EPG tends to " + g(r.ceiling_epg) + "." })
    ];
    return out;
  }

  function renderCheck(r) {
    return [
      el("p", { class: "headline", text: r.pools + " pools of " + r.pool_size + " animals" }),
      el("p", { class: "big", text: "≥ " + p3(r.detection) }),
      el("p", { text: "Probability that eggs are found " + condition(r) + "." }),
      el("p", { class: "muted", text: ("Method: " + r.method + ". " + groupText(r)).trim() })
    ];
  }

  function renderNegative(r) {
    const out = [el("p", { class: "headline", text: "All " + r.pools + " pools of " + r.pool_size + " animals negative" })];
    if (r.upper_limit === null) {
      out.push(el("p", { class: "big", text: "Nothing excluded" }));
      out.push(el("p", { text: "Even if every animal excreted " + g(r.threshold) + " EPG, all pools would be negative with probability above " +
        g(Number((1 - r.conf).toPrecision(6))) + ". Count more pools or use a more sensitive reading." }));
    } else {
      out.push(el("p", { class: "big", text: "≤ " + pct(r.upper_limit) }));
      out.push(el("p", { text: "of the animals excrete " + g(r.threshold) + " EPG or more (" + pct(r.conf) +
        " confidence). Animals that excrete less are not covered by this result." }));
    }
    out.push(el("p", { class: "muted", text: ("Method: " + r.method + ". " + groupText(r)).trim() }));
    return out;
  }

  function renderFarm(r) {
    const groups = r.age_groups.map(function (gr) {
      return [gr.age_group, gr.pools === null ? "not reachable" : String(gr.pools), gr.pools === null ? "-" : String(gr.animals),
              el("span", {}, gr.parasites.reduce(function (acc, name, i) {
                if (i) acc.push(", ");
                acc.push(italicise(name));
                return acc;
              }, []))];
    });
    const parasites = r.parasites.map(function (row) {
      return [italicise(row.parasite), row.age_group, row.pools === null ? "not reachable" : String(row.pools),
              row.validated_profile ? "validated for pig faeces" : "nominal (detection overstated)"];
    });
    return [
      el("p", { class: "headline", text: "Each parasite found with probability " + g(r.conf) + " " + condition(r) +
        " in the age group sampled; pools of " + r.pool_size + " animals." }),
      table(["Age group", "Pools", "Animals", "Parasites looked for"], groups, [false, true, true, false]),
      table(["Parasite", "Age group", "Pools", "Method profile"], parasites, [false, false, true, false]),
      el("p", { class: "muted" }, ["One pooled sample is read for all parasites, so an age group needs the largest number of pools " +
        "among its parasites. Only ", el("i", { text: "Ascaris suum" }), " eggs have a profile validated in pig faeces; for the " +
        "others the nominal method overstates detection, so calibrate your own profile with mcmaster-epg and use it in the Plan tab."])
    ];
  }

  function renderTargets(r) {
    const head = ["Parasite"].concat(r.age_groups.map(function (gr, i) {
      return el("span", {}, [gr, el("span", { class: "n", text: "n = " + r.samples[i] })]);
    }));
    const rows = r.parasites.map(function (p) {
      return [italicise(p.parasite)].concat(p.positive_pct.map(function (v, i) {
        const text = v.toFixed(1) + "%" + (p.mean_count === null || p.mean_count[i] === null ? "" : ", " + g(p.mean_count[i]));
        const cell = el("span", {}, [text]);
        if (r.age_groups[i] === p.target) { cell.appendChild(document.createTextNode(" ")); cell.appendChild(el("span", { class: "tag", text: "sampled" })); }
        return cell;
      }));
    });
    const node = table(head, rows, head.map(function (_, i) { return i > 0; }));
    node.querySelectorAll("td").forEach(function (td) { if (td.querySelector(".tag")) td.classList.add("target"); });
    return [
      el("p", { class: "headline", text: "Positive samples and mean count of the positive samples (eggs or oocysts per gram)" }),
      node,
      el("p", { class: "muted" }, ["Kochanowski et al. 2017, J Vet Res 61:459, 70 farms in Poland. Eggs of ",
        italicise("Oesophagostomum spp."), ", ", italicise("Ascaris suum"), " and ", italicise("Trichuris suis"),
        " in suckling piglets were attributed in the article to passage of ingested eggs, not to infection."])
    ];
  }

  const RENDER = { plan: renderPlan, check: renderCheck, negative: renderNegative, farm: renderFarm, targets: renderTargets };

  function commandText(argv) {
    return "fecpool " + argv.map(function (a) { return /^[A-Za-z0-9_.\-]+$/.test(a) ? a : "'" + a.replace(/'/g, "'\\''") + "'"; }).join(" ");
  }

  function render(t, req, response) {
    const box = $("output");
    box.textContent = "";
    const section = el("div", { class: "result" });
    if (response.exit !== 0) {
      section.appendChild(el("div", { class: "errorbox" }, [el("pre", { text: response.error })]));
    } else {
      RENDER[t](response.result).forEach(function (node) { section.appendChild(node); });
      const out = el("details", {}, [el("summary", { text: "Program output" }), el("pre", { class: "out", text: response.text })]);
      section.appendChild(out);
    }
    const cmd = commandText(req.argv);
    const copy = el("button", { type: "button", text: "Copy" });
    copy.addEventListener("click", function () {
      navigator.clipboard.writeText(cmd).then(function () { copy.textContent = "Copied"; }, function () { copy.textContent = "Select and copy"; });
    });
    const cmdNote = req.profile !== null ? " (profile.json is the file you chose)" : "";
    section.appendChild(el("details", { open: "" }, [el("summary", { text: "Equivalent command" + cmdNote }),
      el("div", { class: "cmd" }, [el("pre", { class: "out", text: cmd }), copy])]));
    box.appendChild(section);
  }

  async function run() {
    if (!ready || busy) return;
    clearErrors();
    let req;
    try {
      req = buildRequest(tool);
    } catch (e) {
      if (e instanceof InputError) { showFieldError(e); $("status").textContent = "Check the marked field."; return; }
      throw e;
    }
    busy = true;
    updateRunButton();
    $("status").textContent = "Calculating...";
    const response = await call(req.argv, req.profile);
    window.fecpoolLast = { argv: req.argv, response: response };
    render(tool, req, response);
    $("status").textContent = response.exit === 0 ? "Done." : "Not calculated: see the message below.";
    busy = false;
    updateRunButton();
  }

  // ------------------------------------------------------------------ layout
  function updateRunButton() { $("run").disabled = !ready || busy; }

  function updateMethod() {
    const src = source();
    document.querySelectorAll("[data-source]").forEach(function (node) { node.hidden = node.dataset.source !== src || tool === "farm"; });
    $("multiplier-row").hidden = $("variant").value !== "other";
    const farm = tool === "farm";
    document.querySelectorAll("[data-method-only]").forEach(function (node) {
      if (!node.dataset.source) node.hidden = farm;
    });
    $("farm-method-note").hidden = !farm;
    $("method-set").disabled = tool === "targets";
    $("aim-set").disabled = tool === "targets";
    $("prevalence-row").hidden = tool === "negative";
    $("conf-label").textContent = tool === "negative" ? "Confidence (%)" : "Probability of finding eggs (%)";
  }

  function selectTool(t, focus) {
    if (TOOLS.indexOf(t) === -1) t = "plan";
    tool = t;
    TOOLS.forEach(function (name) {
      $("tab-" + name).setAttribute("aria-selected", String(name === t));
      $("tab-" + name).tabIndex = name === t ? 0 : -1;
      $("tool-" + name).hidden = name !== t;
    });
    if (focus) $("tab-" + t).focus();
    $("output").textContent = "";
    $("status").textContent = "";
    clearErrors();
    updateMethod();
    if (location.hash.slice(1) !== t) history.replaceState(null, "", "#" + t);
    if (t === "targets" && ready) run();
  }

  function init() {
    document.querySelectorAll(".tabs button").forEach(function (b) {
      b.addEventListener("click", function () { selectTool(b.dataset.tool); });
      b.addEventListener("keydown", function (e) {
        const i = TOOLS.indexOf(b.dataset.tool);
        if (e.key === "ArrowRight") { selectTool(TOOLS[(i + 1) % TOOLS.length], true); e.preventDefault(); }
        if (e.key === "ArrowLeft") { selectTool(TOOLS[(i + TOOLS.length - 1) % TOOLS.length], true); e.preventDefault(); }
      });
    });
    document.querySelectorAll("input[name=source]").forEach(function (r) { r.addEventListener("change", updateMethod); });
    $("variant").addEventListener("change", updateMethod);
    $("profile-file").addEventListener("change", function () {
      profileText = null;
      const file = this.files[0];
      if (!file) return;
      if (file.size > C.MAX_FILE_BYTES) { $("status").textContent = "The profile file is larger than 1 MB."; this.value = ""; return; }
      file.text().then(function (text) { profileText = text; });
    });
    $("run").addEventListener("click", run);
    document.querySelectorAll(".inputs input, .tools input").forEach(function (input) {
      input.addEventListener("keydown", function (e) { if (e.key === "Enter") run(); });
    });
    selectTool(location.hash.slice(1) || "plan");
    startEngine();
  }

  init();
})();
