"use strict";

// Ruota zodiacale in SVG. Espone window.renderWheel(svg, ruota).
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const VS = "\uFE0E"; // selettore di variante testuale: evita le emoji
  const CX = 300, CY = 300;
  const R_OUT = 285, R_SIGN = 238, R_NUM = 212, R_IN = 100;
  const POINT_RADII = [180, 152, 124];
  const MIN_GAP = 10; // gradi
  const FONT = '"Segoe UI Symbol","Noto Sans Symbols 2","Noto Sans Symbols","DejaVu Sans",system-ui,sans-serif';

  const SIGNS = [
    ["Ariete", "\u2648"], ["Toro", "\u2649"], ["Gemelli", "\u264A"], ["Cancro", "\u264B"],
    ["Leone", "\u264C"], ["Vergine", "\u264D"], ["Bilancia", "\u264E"], ["Scorpione", "\u264F"],
    ["Sagittario", "\u2650"], ["Capricorno", "\u2651"], ["Acquario", "\u2652"], ["Pesci", "\u2653"],
  ];
  const POINTS = {
    nodo_nord: ["Nodo Nord", "\u260A"],
    nodo_sud: ["Nodo Sud", "\u260B"],
    saturno: ["Saturno", "\u2644"],
    plutone: ["Plutone", "\u2647"],
    chirone: ["Chirone", "\u26B7"],
    lilith: ["Lilith", "\u26B8"],
    sole: ["Sole", "\u2609"],
    luna: ["Luna", "\u263D"],
  };

  const mod = (x) => ((x % 360) + 360) % 360;

  function node(tag, attrs, parent) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, String(attrs[k]));
    if (parent) parent.appendChild(n);
    return n;
  }

  function label(str, x, y, size, color, parent, extra) {
    const t = node("text", Object.assign({
      x: x.toFixed(1), y: y.toFixed(1), "text-anchor": "middle", "dominant-baseline": "central",
      "font-size": size,
    }, extra || {}), parent);
    t.style.fill = color;
    t.style.fontFamily = FONT;
    t.textContent = str;
    return t;
  }

  function fmtPos(lon) {
    const inSign = mod(lon) % 30;
    const deg = Math.floor(inSign);
    const min = Math.min(Math.floor((inSign - deg) * 60), 59); // troncamento, come il backend
    const sign = SIGNS[Math.floor(mod(lon) / 30) % 12][0];
    return sign + " " + deg + "\u00B0" + String(min).padStart(2, "0") + "'";
  }

  const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];
  // Ordine della legenda: prima i tre punti delle schede in alto, poi quelli della lettura.
  const LEGEND_ORDER = ["sole", "luna", "asc", "nodo_nord", "nodo_sud", "saturno", "plutone", "chirone", "lilith"];

  const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");

  function signDeg(lon) {
    const inSign = mod(lon) % 30;
    const deg = Math.floor(inSign);
    const min = Math.min(Math.floor((inSign - deg) * 60), 59);
    return [SIGNS[Math.floor(mod(lon) / 30) % 12][0], deg + "\u00B0" + String(min).padStart(2, "0") + "'"];
  }

  function row(tbody, cells) {
    const tr = document.createElement("tr");
    cells.forEach((c, i) => {
      const td = document.createElement(i === 0 ? "th" : "td");
      if (i === 0) td.scope = "row";
      td.textContent = c;
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  }

  function describe(p) {
    const name = POINTS[p.chiave][0];
    const sg = p.segno ? p.segno.charAt(0).toUpperCase() + p.segno.slice(1) : null;
    let pos = sg && p.grado ? sg + " " + p.grado : fmtPos(p.lon);
    if (Number.isInteger(p.casa) && p.casa >= 1 && p.casa <= 12) pos += " \u00B7 Casa " + ROMAN[p.casa - 1];
    if (p.retro) pos += " \u00B7 moto retrogrado";
    return { name, pos };
  }

  function legendItem(list, mark, markClass, name, pos, key) {
    const li = document.createElement("li");
    if (key) li.dataset.punto = key;
    const m = document.createElement("span");
    m.className = markClass;
    m.setAttribute("aria-hidden", "true");
    m.textContent = mark;
    const testo = document.createElement("span");
    const b = document.createElement("strong");
    b.textContent = name;
    testo.append(b);
    if (pos) {
      const s = document.createElement("span");
      s.className = "pos";
      s.textContent = pos;
      testo.append(" ", s);
    }
    li.append(m, testo);
    list.appendChild(li);
  }

  // extra (facoltativo): { legenda: <ul>, didascalia: <p> } per la legenda e per il nome del simbolo toccato.
  function renderWheel(svg, ruota, extra) {
    svg.replaceChildren();
    if (!ruota) return;
    const legenda = extra && extra.legenda, didascalia = extra && extra.didascalia;
    const tabella = extra && extra.tabella, sistema = extra && extra.sistema;
    const cusps = Array.isArray(ruota.cuspidi) && ruota.cuspidi.length === 12 ? ruota.cuspidi : null;
    const asc = typeof ruota.asc === "number" ? ruota.asc : (cusps ? cusps[0] : null);
    const hasHouses = cusps !== null && asc !== null;
    const base = hasHouses ? asc : 0; // longitudine posta a sinistra

    // longitudine eclittica -> angolo (senso antiorario, base a ore 9)
    const rad = (lon) => ((180 + mod(lon - base)) * Math.PI) / 180;
    const px = (lon, r) => CX + r * Math.cos(rad(lon));
    const py = (lon, r) => CY - r * Math.sin(rad(lon));

    const ink = "var(--testo)", soft = "var(--tenue)", gold = "var(--oro)", pale = "var(--oro-chiaro)", edge = "var(--bordo)";

    const g = node("g", {}, svg);
    node("circle", { cx: CX, cy: CY, r: R_OUT, fill: "none" }, g).style.stroke = ink;
    node("circle", { cx: CX, cy: CY, r: R_SIGN, fill: "none" }, g).style.stroke = ink;
    node("circle", { cx: CX, cy: CY, r: R_IN, fill: "none" }, g).style.stroke = edge;
    g.firstChild.style.strokeWidth = "2";
    g.firstChild.style.fill = "var(--carta)";

    // segni: divisori ogni 30 gradi e simbolo a meta' settore
    for (let i = 0; i < 12; i++) {
      const start = i * 30;
      const ln = node("line", {
        x1: px(start, R_SIGN).toFixed(1), y1: py(start, R_SIGN).toFixed(1),
        x2: px(start, R_OUT).toFixed(1), y2: py(start, R_OUT).toFixed(1),
      }, g);
      ln.style.stroke = ink;
      const mid = start + 15;
      const t = label(SIGNS[i][1] + VS, px(mid, (R_OUT + R_SIGN) / 2), py(mid, (R_OUT + R_SIGN) / 2), 28, gold, g, { class: "w-segno" });
      node("title", {}, t).textContent = SIGNS[i][0];
    }

    // XII casa in evidenza: il settore tra la cuspide XII e l'Ascendente, sotto le linee
    if (hasHouses) {
      const a = cusps[11], b = cusps[0];
      const big = mod(b - a) > 180 ? 1 : 0;
      const f = (v) => v.toFixed(1);
      const sector = node("path", {
        d: "M" + f(px(a, R_SIGN)) + " " + f(py(a, R_SIGN)) +
           " A" + R_SIGN + " " + R_SIGN + " 0 " + big + " 0 " + f(px(b, R_SIGN)) + " " + f(py(b, R_SIGN)) +
           " L" + f(px(b, R_IN)) + " " + f(py(b, R_IN)) +
           " A" + R_IN + " " + R_IN + " 0 " + big + " 1 " + f(px(a, R_IN)) + " " + f(py(a, R_IN)) + " Z",
      }, g);
      sector.style.fill = "var(--lavanda-forte)";
      node("title", {}, sector).textContent = "XII casa";
    }

    // case
    if (hasHouses) {
      for (let i = 0; i < 12; i++) {
        const c = cusps[i];
        const angular = i % 3 === 0;
        const ln = node("line", {
          x1: px(c, R_IN).toFixed(1), y1: py(c, R_IN).toFixed(1),
          x2: px(c, R_SIGN).toFixed(1), y2: py(c, R_SIGN).toFixed(1),
        }, g);
        ln.style.stroke = angular ? ink : edge;
        ln.style.strokeWidth = angular ? "1.6" : "1";
        const next = cusps[(i + 1) % 12];
        const span = mod(next - c) || 30;
        const mid = c + span / 2;
        const num = label(String(i + 1), px(mid, R_NUM), py(mid, R_NUM), 16, soft, g, { class: "w-casa" });
        node("title", {}, num).textContent = "Casa " + ROMAN[i];
      }
      // asse Ascendente - Discendente evidenziato con etichetta
      const axis = node("line", {
        x1: px(asc, R_IN).toFixed(1), y1: py(asc, R_IN).toFixed(1),
        x2: px(asc, R_OUT).toFixed(1), y2: py(asc, R_OUT).toFixed(1),
      }, g);
      axis.style.stroke = gold;
      axis.style.strokeWidth = "3";
      node("title", {}, axis).textContent = "Ascendente: " + fmtPos(asc);
    }

    // punti: ordinamento deterministico e assegnazione ai raggi
    const pts = (ruota.punti || [])
      .filter((p) => POINTS[p.chiave] && typeof p.lon === "number")
      .map((p) => Object.assign({}, p, { lon: mod(p.lon) }))
      .sort((a, b) => a.lon - b.lon || (a.chiave < b.chiave ? -1 : 1));
    // Sullo schermo piccolo i simboli sono più grandi (vedi style.css): anelli più distanti tra loro.
    const radii = window.matchMedia && window.matchMedia("(max-width: 480px)").matches ? [186, 151, 116] : POINT_RADII;
    const placed = radii.map(() => []);
    pts.forEach((p, idx) => {
      let level = -1;
      for (let l = 0; l < radii.length && level < 0; l++) {
        const clash = placed[l].some((q) => {
          const d = Math.abs(q.lon - p.lon);
          return Math.min(d, 360 - d) < MIN_GAP;
        });
        if (!clash) level = l;
      }
      p.nudge = 0;
      if (level < 0) {
        level = idx % radii.length;
        p.nudge = 4 * (1 + Math.floor(idx / radii.length)); // piccolo spostamento angolare
      }
      placed[level].push(p);
      p.level = level;
    });

    // asse dei nodi: linea tratteggiata da Nodo Nord a Nodo Sud, sotto i simboli
    const nn = pts.find((p) => p.chiave === "nodo_nord"), ns = pts.find((p) => p.chiave === "nodo_sud");
    if (nn && ns) {
      const ax = node("line", {
        x1: px(nn.lon, R_SIGN - 10).toFixed(1), y1: py(nn.lon, R_SIGN - 10).toFixed(1),
        x2: px(ns.lon, R_SIGN - 10).toFixed(1), y2: py(ns.lon, R_SIGN - 10).toFixed(1),
      }, g);
      ax.style.stroke = gold;
      ax.style.strokeWidth = "1.5";
      ax.style.strokeDasharray = "5 5";
      ax.style.opacity = ".6";
      node("title", {}, ax).textContent = "Asse dei nodi";
    }

    pts.forEach((p) => {
      const r = radii[p.level];
      const x = px(p.lon + p.nudge, r), y = py(p.lon + p.nudge, r);
      // piccolo trattino sul bordo interno dello zodiaco
      const tick = node("line", {
        x1: px(p.lon, R_SIGN).toFixed(1), y1: py(p.lon, R_SIGN).toFixed(1),
        x2: px(p.lon, R_SIGN - 8).toFixed(1), y2: py(p.lon, R_SIGN - 8).toFixed(1),
      }, g);
      tick.style.stroke = gold;
      tick.style.strokeWidth = "1.5";

      const grp = node("g", { "data-punto": p.chiave }, g);
      const glyph = POINTS[p.chiave][1];
      // area di tocco invisibile ma più grande del simbolo, comoda col dito
      const hit = node("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: 22 }, grp);
      hit.style.fill = "transparent";
      const t = label(glyph + VS, x, y, 32, ink, grp, { class: "w-punto" });
      const d = describe(p);
      node("title", {}, grp).textContent = d.name + " \u2014 " + d.pos;
      if (p.retro) {
        const rr = label("R", x + 16, y + 12, 14, gold, grp, { class: "w-retro" });
        rr.style.fontWeight = "700";
      }
      t.setAttribute("aria-hidden", "true");
    });

    const find = (k) => pts.find((p) => p.chiave === k);

    // legenda e tocco sui simboli
    if (legenda) {
      legenda.replaceChildren();
      LEGEND_ORDER.forEach((k) => {
        if (k === "asc") {
          if (hasHouses) legendItem(legenda, "AC", "glifo sigla", "Ascendente", fmtPos(asc));
          return;
        }
        const p = find(k);
        if (!p) return;
        const d = describe(p);
        legendItem(legenda, POINTS[k][1] + VS, "glifo", d.name, d.pos, k);
      });
      if (nn && ns) legendItem(legenda, "", "campione asse", "Asse dei nodi", "da dove vieni e verso dove vai");
      if (hasHouses) legendItem(legenda, "", "campione dodicesima", "XII casa", "ciò che resta in ombra");
      if (pts.some((p) => p.retro)) legendItem(legenda, "R", "glifo sigla", "Retrogrado", "il pianeta sembra tornare indietro");
    }
    // tabella delle posizioni, per chi vuole i gradi esatti
    if (tabella) {
      tabella.replaceChildren();
      const houseOf = (p) => (Number.isInteger(p.casa) && p.casa >= 1 && p.casa <= 12 ? ROMAN[p.casa - 1] : "\u2014");
      LEGEND_ORDER.forEach((k) => {
        if (k === "asc") {
          if (hasHouses) row(tabella, ["Ascendente"].concat(signDeg(asc), ["I"]));
          return;
        }
        const p = find(k);
        if (!p) return;
        const [sg, dg] = signDeg(p.lon);
        row(tabella, [POINTS[k][0], p.segno ? cap(p.segno) : sg, (p.grado || dg) + (p.retro ? " R" : ""), houseOf(p)]);
      });
      if (hasHouses) row(tabella, ["Medio Cielo"].concat(signDeg(cusps[9]), ["X"]));
    }
    if (sistema) {
      const nomi = { placidus: "Placidus", porfirio: "Porfirio" };
      sistema.textContent = hasHouses
        ? "Case calcolate con il sistema " + (nomi[ruota.sistema] || ruota.sistema || "") + ". R indica il moto retrogrado."
        : "Senza l'ora di nascita le case non si possono calcolare. R indica il moto retrogrado.";
    }

    svg.onclick = (e) => {
      const grp = e.target.closest && e.target.closest("g[data-punto]");
      if (!grp) return;
      const p = find(grp.getAttribute("data-punto"));
      if (!p) return;
      const d = describe(p);
      if (didascalia) didascalia.textContent = d.name + " \u2014 " + d.pos;
      svg.querySelectorAll("g[data-punto]").forEach((n) => n.classList.toggle("scelto", n === grp));
      if (legenda) legenda.querySelectorAll("li").forEach((li) => li.classList.toggle("scelto", li.dataset.punto === p.chiave));
    };

    // descrizione accessibile
    const bits = [];
    if (hasHouses) bits.push("Ascendente " + SIGNS[Math.floor(mod(asc) / 30) % 12][0]);
    const sole = find("sole"), luna = find("luna");
    if (sole) bits.push("Sole in " + SIGNS[Math.floor(sole.lon / 30) % 12][0]);
    if (luna) bits.push("Luna in " + SIGNS[Math.floor(luna.lon / 30) % 12][0]);
    svg.setAttribute("aria-label", "Ruota del tema" + (bits.length ? ": " + bits.join(", ") : " natale"));
    svg.setAttribute("font-size", "14");
  }

  window.renderWheel = renderWheel;
})();
