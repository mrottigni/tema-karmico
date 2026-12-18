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

  function renderWheel(svg, ruota) {
    svg.replaceChildren();
    if (!ruota) return;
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
      const t = label(SIGNS[i][1] + VS, px(mid, (R_OUT + R_SIGN) / 2), py(mid, (R_OUT + R_SIGN) / 2), 28, gold, g);
      node("title", {}, t).textContent = SIGNS[i][0];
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
        const num = label(String(i + 1), px(mid, R_NUM), py(mid, R_NUM), 16, soft, g);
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
    const placed = POINT_RADII.map(() => []);
    pts.forEach((p, idx) => {
      let level = -1;
      for (let l = 0; l < POINT_RADII.length && level < 0; l++) {
        const clash = placed[l].some((q) => {
          const d = Math.abs(q.lon - p.lon);
          return Math.min(d, 360 - d) < MIN_GAP;
        });
        if (!clash) level = l;
      }
      p.nudge = 0;
      if (level < 0) {
        level = idx % POINT_RADII.length;
        p.nudge = 4 * (1 + Math.floor(idx / POINT_RADII.length)); // piccolo spostamento angolare
      }
      placed[level].push(p);
      p.level = level;
    });

    pts.forEach((p) => {
      const r = POINT_RADII[p.level];
      const x = px(p.lon + p.nudge, r), y = py(p.lon + p.nudge, r);
      // piccolo trattino sul bordo interno dello zodiaco
      const tick = node("line", {
        x1: px(p.lon, R_SIGN).toFixed(1), y1: py(p.lon, R_SIGN).toFixed(1),
        x2: px(p.lon, R_SIGN - 8).toFixed(1), y2: py(p.lon, R_SIGN - 8).toFixed(1),
      }, g);
      tick.style.stroke = gold;
      tick.style.strokeWidth = "1.5";

      const grp = node("g", {}, g);
      const [name, glyph] = POINTS[p.chiave];
      const t = label(glyph + VS, x, y, 32, ink, grp);
      const sg = p.segno ? p.segno.charAt(0).toUpperCase() + p.segno.slice(1) : null;
      let desc = name + " \u2014 " + (sg && p.grado ? sg + " " + p.grado : fmtPos(p.lon));
      if (Number.isInteger(p.casa) && p.casa >= 1 && p.casa <= 12) desc += " \u00B7 Casa " + ROMAN[p.casa - 1];
      if (p.retro) desc += " \u00B7 moto retrogrado";
      node("title", {}, grp).textContent = desc;
      if (p.retro) {
        const rr = label("R", x + 16, y + 12, 14, gold, grp);
        rr.style.fontWeight = "700";
      }
      t.setAttribute("aria-hidden", "true");
    });

    // descrizione accessibile
    const find = (k) => pts.find((p) => p.chiave === k);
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
