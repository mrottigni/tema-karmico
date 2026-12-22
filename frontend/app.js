"use strict";

// Segnaposto: da sostituire con l'indirizzo reale del codice sorgente al deploy.
const SOURCE_URL = "https://github.com/mrottigni/tema-karmico";

const $ = (id) => document.getElementById(id);
const el = {
  form: $("modulo"), nome: $("nome"), data: $("data"), ora: $("ora"), oraIgnota: $("ora-ignota"),
  citta: $("citta"), elenco: $("citta-elenco"), cittaStato: $("citta-stato"), scost: $("scostamento"),
  errore: $("errore"), calcola: $("calcola"), stato: $("stato"), risultato: $("risultato"),
  titolo: $("r-titolo"), luogo: $("r-luogo"), fuso: $("r-fuso"), sintesi: $("r-sintesi"),
  avvisi: $("r-avvisi"), ruota: $("ruota"), sezioni: $("r-sezioni"), copia: $("copia"),
  stampa: $("stampa"), esito: $("copia-esito"), avanzate: document.querySelector("details.avanzate"),
  indice: $("r-indice"), legenda: $("r-legenda"), didascalia: $("ruota-didascalia"), tornaSu: $("torna-su"),
  condivisione: $("condivisione"), immagine: $("immagine"), whatsapp: $("whatsapp"),
  immagineInvia: $("immagine-invia"), immagineEsito: $("immagine-esito"),
  nuovo: $("nuovo"), tabella: $("r-posizioni"), sistema: $("r-sistema"),
};
const TITOLO = document.title;

el.sorgente = $("sorgente");
el.sorgente.href = SOURCE_URL;

let selected = null;   // { id, label }
let options = [];      // risultati correnti dell'autocompletamento
let active = -1;
let timer = null;
let searchSeq = 0;
let calcSeq = 0;
let lastBody = null;   // parametri dell'ultimo calcolo riuscito
const PLACEHOLDER = el.citta.placeholder;
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function cap(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : ""; }

const PROV_PREFIX = /^(?:provincia (?:dell'\s*|(?:della|del|di)\s+)|citt\u00e0 metropolitana di\s+|libero consorzio comunale di\s+)/i;

let regionNames = null;
try { regionNames = new Intl.DisplayNames(["it"], { type: "region" }); } catch { /* browser senza supporto */ }
function countryName(code) {
  try { return (regionNames && regionNames.of(code)) || code; } catch { return code; }
}

function cityLabel(c) {
  const parts = [c.nome];
  const norm = (t) => t.replace(/[\u2019\u2018`\u00b4]/g, "'").toLowerCase();
  const prov = c.provincia ? norm(c.provincia) : "";
  const name = norm(c.nome);
  const bare = prov.replace(PROV_PREFIX, "");
  // "L'Aquila" / "Provincia dell'Aquila", "La Spezia" / "Provincia della Spezia": articolo fuso con la preposizione
  const noArt = name.replace(/^(?:l'|la |lo |il |le |gli |i )\s*/, "");
  if (prov && prov !== name && bare !== name && bare !== noArt) parts.push(c.provincia);
  if (c.regione) parts.push(c.regione);
  let s = parts.join(", ");
  if (c.nazione && c.nazione !== "IT") s += " (" + countryName(c.nazione) + ")";
  return s;
}

// Confronto che ignora maiuscole, accenti, apostrofi tipografici e spazi in più.
function fold(t) {
  return t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[\u2019\u2018`\u00b4]/g, "'")
    .replace(/\s+/g, " ").trim().toLowerCase();
}

// Posizione del luogo che corrisponde a quanto scritto: l'etichetta intera, oppure il solo nome
// (il primo, perché l'elenco arriva ordinato per importanza), oppure l'unico risultato.
function matchTyped(list, text) {
  const t = fold(text);
  if (!t || !list.length) return -1;
  let i = list.findIndex((c) => fold(cityLabel(c)) === t);
  if (i < 0) i = list.findIndex((c) => fold(c.nome) === t);
  if (i < 0 && list.length === 1) i = 0;
  return i;
}

function showError(msg) {
  el.errore.textContent = msg || "";
  el.errore.hidden = !msg;
}

// ---------- Autocompletamento ----------

function closeList() {
  el.elenco.hidden = true;
  el.citta.setAttribute("aria-expanded", "false");
  el.citta.removeAttribute("aria-activedescendant");
  active = -1;
}

function setActive(i) {
  const items = el.elenco.querySelectorAll("li[role=option]");
  items.forEach((li, k) => li.setAttribute("aria-selected", k === i ? "true" : "false"));
  active = i;
  if (i >= 0 && items[i]) {
    el.citta.setAttribute("aria-activedescendant", items[i].id);
    items[i].scrollIntoView({ block: "nearest" });
  } else {
    el.citta.removeAttribute("aria-activedescendant");
  }
}

function renderList(list, message) {
  el.elenco.replaceChildren();
  options = list;
  if (!list.length) {
    const li = document.createElement("li");
    li.className = "vuoto";
    li.textContent = message;
    el.elenco.appendChild(li);
    el.cittaStato.textContent = message;
  } else {
    list.forEach((c, i) => {
      const li = document.createElement("li");
      li.id = "opt-" + i;
      li.setAttribute("role", "option");
      li.setAttribute("aria-selected", "false");
      li.textContent = cityLabel(c);
      li.addEventListener("mousedown", (e) => { e.preventDefault(); choose(i); });
      li.addEventListener("click", () => choose(i));  // tocchi su telefono, se il mousedown non arriva
      el.elenco.appendChild(li);
    });
    el.cittaStato.textContent = list.length + (list.length === 1 ? " luogo trovato" : " luoghi trovati");
  }
  el.elenco.hidden = false;
  el.citta.setAttribute("aria-expanded", "true");
  active = -1;
}

function choose(i) {
  const c = options[i];
  if (!c) return;
  clearTimeout(timer);
  searchSeq++;
  selected = { id: c.id, label: cityLabel(c) };
  el.citta.value = selected.label;
  closeList();
}

// Si cerca solo il nome, cioè quanto viene prima della prima virgola: cancellando «Venezia, Veneto»
// lettera per lettera la ricerca resta «Venezia» e la risposta già avuta si riusa senza chiederla di nuovo.
const queryOf = (text) => text.split(",")[0].trim();
let cache = { q: null, list: null };

async function fetchPlaces(q) {
  if (cache.q === q) return cache.list;
  const r = await fetch("/api/citta?q=" + encodeURIComponent(q));
  if (r.status === 429) throw new Error("troppe");
  if (!r.ok) throw new Error();
  const list = await r.json();
  cache = { q, list };
  return list;
}

async function search(q) {
  const seq = ++searchSeq;
  try {
    const list = await fetchPlaces(q);
    if (seq !== searchSeq) return;
    renderList(list, "Nessun luogo trovato");
  } catch (err) {
    if (seq === searchSeq) renderList([], err.message === "troppe"
      ? "Troppe ricerche in poco tempo: aspetta qualche secondo"
      : "Ricerca non disponibile, riprova");
  }
}

el.citta.addEventListener("input", () => {
  selected = null;
  clearTimeout(timer);
  searchSeq++;
  const q = queryOf(el.citta.value);
  if (q.length < 2) { searchSeq++; closeList(); return; }
  timer = setTimeout(() => search(q), 300);
});

// Dopo un calcolo il campo contiene il luogo scelto: al primo clic lo seleziono tutto, così si scrive il nuovo
// luogo senza doverlo cancellare.
el.citta.addEventListener("focus", () => { if (selected && el.citta.value) el.citta.select(); });

el.citta.addEventListener("keydown", (e) => {
  const open = !el.elenco.hidden && options.length > 0;
  if (e.key === "ArrowDown" && open) { e.preventDefault(); setActive((active + 1) % options.length); }
  else if (e.key === "ArrowUp" && open) { e.preventDefault(); setActive((active - 1 + options.length) % options.length); }
  else if (e.key === "Enter" && open) {
    e.preventDefault();
    const typed = matchTyped(options, el.citta.value);
    choose(active >= 0 ? active : (typed >= 0 ? typed : 0));
  }
  else if (e.key === "Escape" && !el.elenco.hidden) { e.preventDefault(); closeList(); }
});
el.citta.addEventListener("blur", () => {
  if (!selected && !el.elenco.hidden) {
    const i = matchTyped(options, el.citta.value);
    if (i >= 0) { choose(i); return; }
  }
  closeList();
});

// Luogo scritto per intero senza sceglierlo dall'elenco: lo cerco e, se è chiaro quale sia, lo prendo.
async function resolveTyped() {
  const q = queryOf(el.citta.value);
  if (selected || q.length < 2) return;
  clearTimeout(timer);
  const seq = ++searchSeq;
  let list;
  try { list = await fetchPlaces(q); } catch { return; }
  if (seq !== searchSeq || selected) return;
  const i = matchTyped(list, el.citta.value);
  if (i >= 0) { options = list; choose(i); return; }
  renderList(list, "Nessun luogo trovato");
  el.citta.focus();
}

el.oraIgnota.addEventListener("change", () => {
  el.ora.disabled = el.oraIgnota.checked;
  if (el.oraIgnota.checked) el.ora.value = "";
});

// ---------- Hash ----------

function buildHash(body) {
  const p = new URLSearchParams();
  p.set("d", body.data);
  p.set("o", body.ora || "x");
  p.set("c", String(body.citta_id));
  p.set("u", body.scostamento_utc == null ? "" : String(body.scostamento_utc));
  if (body.nome) p.set("n", body.nome);
  return "#" + p.toString();
}

function validDate(s) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const d = new Date(s + "T00:00:00Z");
  return !isNaN(d) && d.toISOString().slice(0, 10) === s && d.getUTCFullYear() >= 1900 && d.getUTCFullYear() <= 2100;
}
const validTime = (s) => /^([01]\d|2[0-3]):[0-5]\d$/.test(s);
function validOffset(s) { const n = Number(s); return s.trim() !== "" && isFinite(n) && n >= -12 && n <= 14; }

function hashParams() {
  const p = new URLSearchParams(location.hash.replace(/^#/, ""));
  return p.has("d") || p.has("o") || p.has("c") ? p : null;
}

function resetState() {
  clearTimeout(timer);
  searchSeq++;
  closeList();
  selected = null;
  lastBody = null;
  el.form.reset();
  el.ora.disabled = false;
  el.citta.placeholder = PLACEHOLDER;
  el.avanzate.open = false;
  el.risultato.hidden = true;
  el.stato.textContent = "";
  document.title = TITOLO;
  showError("");
}

function loadFromHash() {
  const p = hashParams();
  if (!p) return;
  const problems = [];
  let ok = true;

  const n = p.get("n");
  if (n) el.nome.value = n.slice(0, 100);

  const d = p.get("d");
  if (d && validDate(d)) el.data.value = d; else { ok = false; problems.push("la data"); }

  const o = p.get("o");
  if (o === "x") { el.oraIgnota.checked = true; el.oraIgnota.dispatchEvent(new Event("change")); }
  else if (o && validTime(o)) el.ora.value = o;
  else { ok = false; problems.push("l'ora"); }

  const u = p.get("u");
  if (u) {
    if (validOffset(u)) { el.scost.value = u; el.avanzate.open = true; }
    else { ok = false; problems.push("lo scostamento da UTC"); }
  }

  const c = p.get("c");
  if (c && /^\d+$/.test(c) && Number(c) >= 1 && Number.isSafeInteger(Number(c))) {
    selected = { id: Number(c), label: "" };
    el.citta.value = "";
    el.citta.placeholder = "Luogo indicato nel link: cerca per cambiarlo";
  } else { ok = false; problems.push("il luogo"); }

  if (ok) {
    calculate();
  } else {
    showError("Il link non è completo o contiene dati non validi: controlla " + problems.join(", ") + " e calcola di nuovo.");
  }
}

// ---------- Calcolo e rendering ----------

function readForm() {
  const data = el.data.value;
  if (!validDate(data)) return { error: "Inserisci una data di nascita valida, tra il 1900 e il 2100." };
  let ora = null;
  if (!el.oraIgnota.checked) {
    if (!validTime(el.ora.value)) return { error: "Inserisci l'ora di nascita, oppure spunta «Non conosco l'ora»." };
    ora = el.ora.value;
  }
  if (!selected) return { error: "Scegli il luogo di nascita dall'elenco dei suggerimenti." };
  let off = null;
  const u = el.scost.value.trim();
  if (el.scost.validity.badInput) return { error: "Lo scostamento da UTC deve essere un numero tra -12 e 14." };
  if (u !== "") {
    if (!validOffset(u)) return { error: "Lo scostamento da UTC deve essere un numero tra -12 e 14." };
    off = Number(u);
  }
  const nome = el.nome.value.trim();
  return { body: { data, ora, citta_id: selected.id, scostamento_utc: off, nome: nome || null } };
}

async function calculate() {
  showError("");
  await resolveTyped();
  const f = readForm();
  if (f.error) { showError(f.error); return; }
  el.calcola.disabled = true;
  el.stato.textContent = "Calcolo in corso…";
  const seq = ++calcSeq;
  const ctrl = new AbortController();
  const to = setTimeout(() => ctrl.abort(), 15000);
  try {
    const r = await fetch("/api/tema", {
      signal: ctrl.signal,
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(f.body),
    });
    let payload = null;
    try { payload = await r.json(); } catch { /* risposta non JSON */ }
    if (seq !== calcSeq) return;  // risposta superata da un calcolo più recente
    if (!r.ok || !(payload && payload.luogo)) {
      el.risultato.hidden = true;
      if (r.status === 404 && payload && payload.errore) {
        selected = null;
        el.citta.value = "";
        showError("Città non trovata: scegli di nuovo il luogo");
        el.citta.focus();
      } else {
        showError((!r.ok && payload && payload.errore) || "Si è verificato un errore, riprova più tardi.");
      }
      el.stato.textContent = "";
      return;
    }
    selected = { id: f.body.citta_id, label: cityLabel(payload.luogo) };
    el.citta.value = selected.label;
    lastBody = f.body;
    el.citta.placeholder = PLACEHOLDER;
    history.replaceState(null, "", buildHash(f.body));
    render(payload, f.body);
    el.stato.textContent = "Tema calcolato.";
  } catch (err) {
    if (seq !== calcSeq) return;
    el.risultato.hidden = true;
    showError(err && err.name === "AbortError"
      ? "Il server non risponde: riprova tra poco."
      : "Impossibile contattare il server: controlla la connessione e riprova.");
    el.stato.textContent = "";
  } finally {
    clearTimeout(to);
    if (seq === calcSeq) el.calcola.disabled = false;
  }
}

function fmtDate(iso) { const [y, m, d] = iso.split("-"); return d + "/" + m + "/" + y; }

function fmtOffset(h) {
  const sign = h < 0 ? "-" : "+";
  const a = Math.abs(h);
  const hh = Math.floor(a);
  const mm = Math.round((a - hh) * 60);
  return "UTC" + sign + hh + (mm ? ":" + String(mm).padStart(2, "0") : "");
}

function text(tag, str, cls) {
  const n = document.createElement(tag);
  n.textContent = str;
  if (cls) n.className = cls;
  return n;
}

const DIDASCALIA = $("ruota-didascalia").textContent;

// Salti interni senza toccare l'hash, che contiene i dati del tema da condividere.
function vaiA(target, focus) {
  target.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  focus.focus({ preventScroll: true });
}

function render(data, body) {
  el.titolo.textContent = data.nome ? "Tema di " + data.nome : "Il tuo tema karmico";
  // Il titolo della scheda segue il risultato: si riconosce tra più schede ed è il nome proposto per il PDF.
  document.title = (data.nome ? "Tema di " + data.nome : "Il tuo tema") + " · " + TITOLO;
  const place = cityLabel(data.luogo);
  el.luogo.textContent = place + " · " + fmtDate(body.data) + " · " + (body.ora ? "ore " + body.ora : "ora sconosciuta");
  el.fuso.textContent = "Fuso usato: " + fmtOffset(data.fuso.offset) +
    (data.fuso.manuale ? " (impostato a mano)" : data.fuso.ora_legale ? " (ora legale)" : "");

  el.sintesi.replaceChildren();
  const lunaApprox = !body.ora;
  [["Sole", data.sintesi.sole], ["Luna", data.sintesi.luna], ["Ascendente", data.sintesi.ascendente]].forEach(([k, v]) => {
    const box = document.createElement("div");
    const dd = text("dd", v ? cap(v) : "non calcolabile senza ora");
    if (v && k === "Luna" && lunaApprox) dd.appendChild(text("span", "approssimativa", "qualifica"));
    box.append(text("dt", k), dd);
    el.sintesi.appendChild(box);
  });

  el.avvisi.replaceChildren();
  data.avvisi.forEach((a) => el.avvisi.appendChild(text("li", a.messaggio)));

  el.ruota.replaceChildren();
  el.legenda.replaceChildren();
  el.didascalia.textContent = DIDASCALIA;
  if (typeof window.renderWheel === "function") {
    window.renderWheel(el.ruota, data.ruota,
      { legenda: el.legenda, didascalia: el.didascalia, tabella: el.tabella, sistema: el.sistema });
  }

  el.sezioni.replaceChildren();
  el.indice.replaceChildren();
  data.sezioni.forEach((s) => {
    const sec = document.createElement("section");
    sec.id = "s-" + s.chiave;
    const h = text("h2", s.titolo);
    h.tabIndex = -1;
    sec.appendChild(h);
    // Nell'indice basta la prima parte del titolo: «Nodo Nord — la tua direzione» diventa «Nodo Nord».
    const voce = document.createElement("li");
    const a = text("a", s.titolo.split(" \u2014 ")[0]);
    a.href = "#" + sec.id;
    voce.appendChild(a);
    el.indice.appendChild(voce);
    if (s.posizione) sec.appendChild(text("p", s.posizione, "posizione"));
    s.paragrafi.forEach((p) => sec.appendChild(text("p", p)));
    el.sezioni.appendChild(sec);
  });

  preparaCondivisione(data, body);

  el.risultato.hidden = false;
  el.titolo.focus();
  el.risultato.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
}

// ---------- Immagine e messaggio da condividere ----------

const INDIRIZZO = document.querySelector("link[rel=canonical]").href;
let filePronto = null;  // l'immagine come file, pronta prima del tocco: il telefono chiede che la condivisione sia immediata
let immagineSeq = 0;

// Nel messaggio e nell'immagine vanno solo i segni e l'indirizzo del sito, mai il link con i dati di nascita.
async function preparaCondivisione(data, body) {
  const seq = ++immagineSeq;
  filePronto = null;
  el.condivisione.hidden = true;
  el.immagineEsito.textContent = "";
  const segno = (k) => { const p = data.ruota.punti.find((x) => x.chiave === k); return p ? cap(p.segno) : ""; };
  const nodoNord = segno("nodo_nord"), nodoSud = segno("nodo_sud");
  if (!nodoNord || !nodoSud || typeof window.disegnaImmagine !== "function") return;

  // Senza l'ora la Luna può essere nel segno sbagliato e l'Ascendente non c'è: non si pubblicano.
  const altri = [["Sole", segno("sole")]];
  if (body.ora) altri.push(["Luna", segno("luna")]);
  if (data.sintesi.ascendente) altri.push(["Ascendente", cap(data.sintesi.ascendente)]);

  const messaggio = "Il mio Nodo Sud è in " + nodoSud + " (da dove vengo) e il mio Nodo Nord in " + nodoNord +
    " (verso dove vado). Scopri il tuo tema karmico, è gratis: " + INDIRIZZO;
  el.whatsapp.href = "https://wa.me/?text=" + encodeURIComponent(messaggio);
  el.immagine.setAttribute("aria-label", "Il mio tema karmico: Nodo Sud in " + nodoSud + ", Nodo Nord in " + nodoNord +
    altri.map(([k, v]) => ", " + k + " in " + v).join(""));

  const tela = document.createElement("canvas");  // a parte: un calcolo più recente non si mescola a questo
  let blob = null;
  try {
    await window.disegnaImmagine(tela, { nodoNord, nodoSud, altri });
    blob = await new Promise((ok) => tela.toBlob(ok, "image/png"));
  } catch { /* senza immagine il riquadro resta nascosto */ }
  if (seq !== immagineSeq || !blob) return;
  el.immagine.getContext("2d").drawImage(tela, 0, 0);
  filePronto = new File([blob], "tema-karmico.png", { type: "image/png" });
  el.immagineInvia.textContent = condividiFile() ? "Condividi l'immagine" : "Salva l'immagine";
  el.condivisione.hidden = false;
}

// Sul telefono si apre il menu di condivisione con l'immagine; sul computer si scarica.
function condividiFile() {
  return condividi && typeof navigator.canShare === "function" && navigator.canShare({ files: [filePronto] });
}

// ---------- Eventi ----------

el.form.addEventListener("submit", (e) => { e.preventDefault(); closeList(); calculate(); });

// Sul telefono il pulsante apre il menu di condivisione (WhatsApp, Messaggi…); sul computer copia il link.
const condividi = typeof navigator.share === "function" && window.matchMedia("(pointer: coarse)").matches;
if (condividi) el.copia.textContent = "Condividi";

el.copia.addEventListener("click", async () => {
  const url = lastBody ? location.origin + location.pathname + location.search + buildHash(lastBody) : location.href;
  if (condividi) {
    try {
      await navigator.share({ title: document.title, url });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;  // chiuso dall'utente: niente da fare
    }
  }
  try {
    await navigator.clipboard.writeText(url);
    el.esito.textContent = "Link copiato";
  } catch {
    el.esito.textContent = "Copia non riuscita: copia l'indirizzo dalla barra del browser";
  }
  setTimeout(() => { el.esito.textContent = ""; }, 4000);
});

el.immagineInvia.addEventListener("click", async () => {
  if (!filePronto) return;
  if (condividiFile()) {
    try {
      await navigator.share({ files: [filePronto] });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;  // chiuso dall'utente: niente da fare
    }
  }
  const url = URL.createObjectURL(filePronto);
  const a = document.createElement("a");
  a.href = url;
  a.download = filePronto.name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  el.immagineEsito.textContent = "Immagine salvata tra i download";
  setTimeout(() => { el.immagineEsito.textContent = ""; }, 4000);
});

el.stampa.addEventListener("click", () => window.print());

window.addEventListener("hashchange", () => {
  if (!hashParams()) return;
  resetState();
  loadFromHash();
});

el.indice.addEventListener("click", (e) => {
  const a = e.target.closest("a");
  if (!a) return;
  e.preventDefault();
  const sec = document.getElementById(a.getAttribute("href").slice(1));
  if (sec) vaiA(sec, sec.querySelector("h2"));
});
el.tornaSu.addEventListener("click", (e) => { e.preventDefault(); vaiA(el.risultato, el.titolo); });

// Nuovo calcolo: modulo vuoto, risultato nascosto e indirizzo senza i dati del tema precedente.
el.nuovo.addEventListener("click", () => {
  resetState();
  history.replaceState(null, "", location.pathname + location.search);
  vaiA(document.getElementById("t-modulo"), el.nome);
});

loadFromHash();

// I link «Vai al modulo» e «Calcola il tuo tema» non devono toccare l'hash con i dati condivisi.
for (const link of document.querySelectorAll(".salta, .invito a")) {
  link.addEventListener("click", (e) => {
    e.preventDefault();
    const calmo = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.getElementById("t-modulo").scrollIntoView({ behavior: calmo ? "auto" : "smooth", block: "start" });
    el.nome.focus({ preventScroll: true });
  });
}
