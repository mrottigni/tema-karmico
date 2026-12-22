"use strict";

// Immagine da condividere (1080×1350), disegnata nel browser: non passa dal server.
// Contiene solo i segni: niente nome, gradi, case o dati di nascita, da cui si potrebbe risalire alla data.
(function () {
  const W = 1080, H = 1350, CX = W / 2;
  const TESTO = "#25242b", TENUE = "#5d5c66", ORO = "#b14d24";
  const SERIF = '"Instrument Serif",Georgia,serif', SANS = '"Instrument Sans",system-ui,sans-serif';

  function scritta(c, str, x, y, font, colore, spaziatura) {
    c.font = font;
    c.fillStyle = colore;
    if ("letterSpacing" in c) c.letterSpacing = spaziatura || "0px";
    c.fillText(str, x + (parseFloat(spaziatura) || 0) / 2, y);  // lo spazio dopo l'ultima lettera sposterebbe il centro
  }

  function pianeta(c) {
    const cy = 1510, r = 520;
    const alone = c.createRadialGradient(CX, cy, r * .98, CX, cy, r * 1.16);
    alone.addColorStop(0, "rgba(255,185,138,.55)");
    alone.addColorStop(1, "rgba(255,185,138,0)");
    c.fillStyle = alone;
    c.beginPath(); c.arc(CX, cy, r * 1.16, 0, Math.PI * 2); c.fill();
    const luce = c.createRadialGradient(CX - 130, cy - 300, 0, CX - 130, cy - 300, r * 1.5);
    luce.addColorStop(0, "#fff6ea");
    luce.addColorStop(.28, "#ffd3a6");
    luce.addColorStop(.62, "#ff9e6e");
    luce.addColorStop(1, "#e9674a");
    c.fillStyle = luce;
    c.beginPath(); c.arc(CX, cy, r, 0, Math.PI * 2); c.fill();
  }

  // dati: { nodoSud, nodoNord, altri: [[nome, segno], ...] }, con i segni già in maiuscolo.
  async function disegnaImmagine(canvas, dati) {
    // I caratteri del sito vanno caricati prima: il canvas non li aspetta da solo.
    if (document.fonts) {
      await Promise.all([`150px ${SERIF}`, `italic 48px ${SERIF}`, `600 26px ${SANS}`]
        .map((f) => document.fonts.load(f))).catch(() => { /* restano i caratteri di sistema */ });
    }
    canvas.width = W;
    canvas.height = H;
    const c = canvas.getContext("2d");
    const cielo = c.createLinearGradient(0, 0, 0, H);
    cielo.addColorStop(0, "#ffd8b4");
    cielo.addColorStop(.35, "#ffe9d6");
    cielo.addColorStop(.7, "#fff6ee");
    cielo.addColorStop(1, "#fff");
    c.fillStyle = cielo;
    c.fillRect(0, 0, W, H);
    pianeta(c);

    c.textAlign = "center";
    c.textBaseline = "alphabetic";
    scritta(c, "IL MIO TEMA KARMICO", CX, 120, `600 28px ${SANS}`, TESTO, "5px");

    scritta(c, "Da dove vengo", CX, 250, `italic 50px ${SERIF}`, TENUE);
    scritta(c, dati.nodoSud, CX, 385, `150px ${SERIF}`, TESTO);
    scritta(c, "NODO SUD", CX, 454, `600 26px ${SANS}`, ORO, "4px");

    // freccia dal passato alla direzione
    c.strokeStyle = ORO;
    c.lineWidth = 3;
    c.beginPath();
    c.moveTo(CX, 488); c.lineTo(CX, 554);
    c.moveTo(CX - 13, 540); c.lineTo(CX, 555); c.lineTo(CX + 13, 540);
    c.stroke();

    scritta(c, "Verso dove vado", CX, 625, `italic 50px ${SERIF}`, TENUE);
    scritta(c, dati.nodoNord, CX, 760, `150px ${SERIF}`, TESTO);
    scritta(c, "NODO NORD", CX, 822, `600 26px ${SANS}`, ORO, "4px");

    const passo = 310, inizio = CX - (passo * (dati.altri.length - 1)) / 2;
    dati.altri.forEach(([nome, segno], i) => {
      scritta(c, nome.toUpperCase(), inizio + i * passo, 895, `600 22px ${SANS}`, TENUE, "3px");
      scritta(c, segno, inizio + i * passo, 947, `50px ${SERIF}`, TESTO);
    });

    scritta(c, "Scopri il tuo, è gratis", CX, 1175, `italic 54px ${SERIF}`, TESTO);
    scritta(c, "temakarmico.com", CX, 1255, `600 46px ${SANS}`, TESTO);
  }

  window.disegnaImmagine = disegnaImmagine;
})();
