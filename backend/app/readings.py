"""Caricamento, validazione e selezione dei testi interpretativi."""
import json
from dataclasses import dataclass
from pathlib import Path

from app.chart import KARMIC, PLANETS, SIGNS, Chart, Point

MIN_WORDS, MAX_WORDS = 80, 150

_HOUSES = [str(i) for i in range(1, 13)]
_KARMIC_SECTIONS = {"segni": SIGNS, "case": _HOUSES}

REQUIRED_FILES: dict[str, dict[str, list[str]]] = {
    **{name: _KARMIC_SECTIONS for name in KARMIC},
    "dodicesima": {"segni": SIGNS},
    "retrogradi": {"pianeti": PLANETS[2:]},
    "aspetti_nodi": {"pianeti": PLANETS},
}

NAMES = {
    "sole": "Sole", "luna": "Luna", "mercurio": "Mercurio", "venere": "Venere",
    "marte": "Marte", "giove": "Giove", "saturno": "Saturno", "urano": "Urano",
    "nettuno": "Nettuno", "plutone": "Plutone", "nodo_nord": "Nodo Nord",
    "nodo_sud": "Nodo Sud", "chirone": "Chirone", "lilith": "Lilith",
}

_ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def validate_file(path: Path, check_length: bool = True) -> list[str]:
    """Elenca gli errori del file: chiavi mancanti, testi vuoti e, se check_length, parole fuori 80-150."""
    path = Path(path)
    name = path.stem
    if name not in REQUIRED_FILES:
        return [f"{path.name}: file non previsto"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{path.name}: impossibile leggere il file ({exc})"]

    if not isinstance(data, dict):
        return [f"{path.name}: la radice deve essere un oggetto JSON"]

    errors: list[str] = []
    if not isinstance(data.get("titolo"), str) or not data["titolo"].strip():
        errors.append(f"{name}: titolo mancante")
    for section, keys in REQUIRED_FILES[name].items():
        block = data.get(section)
        if not isinstance(block, dict):
            errors.append(f"{name}.{section}: sezione mancante")
            continue
        for key in keys:
            text = block.get(key)
            if not isinstance(text, str) or not text.strip():
                errors.append(f"{name}.{section}.{key}: testo mancante o vuoto")
                continue
            n = len(text.split())
            if check_length and not MIN_WORDS <= n <= MAX_WORDS:
                errors.append(f"{name}.{section}.{key}: {n} parole (richieste {MIN_WORDS}-{MAX_WORDS})")
    return errors


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    position: str
    paragraphs: list[str]


def _position(p: Point) -> str:
    label = f"{p.sign.capitalize()} {p.degree}"
    if p.house is not None:
        label += f" · Casa {_ROMAN[p.house - 1]}"
    if p.retro:
        label += " · retrogrado"
    return label


class Readings:
    def __init__(self, testi_dir: Path):
        testi_dir = Path(testi_dir)
        errors: list[str] = []
        for name in REQUIRED_FILES:
            errors += validate_file(testi_dir / f"{name}.json", check_length=False)
        if errors:
            raise ValueError("Testi non validi:\n" + "\n".join(errors))
        self._data = {
            name: json.loads((testi_dir / f"{name}.json").read_text(encoding="utf-8"))
            for name in REQUIRED_FILES
        }

    def resolve(self, chart: Chart) -> list[Section]:
        out: list[Section] = []
        for point in chart.karmic:
            d = self._data[point.key]
            paragraphs = [d["segni"][point.sign]]
            if point.house is not None:
                paragraphs.append(d["case"][str(point.house)])
            out.append(Section(point.key, d["titolo"], _position(point), paragraphs))

        if chart.twelfth:
            d = self._data["dodicesima"]
            paragraphs = [d["segni"][chart.twelfth["sign"]]]
            planets = chart.twelfth["planets"]
            if planets:
                paragraphs.append("In XII casa: " + ", ".join(NAMES[k] for k in planets))
            out.append(Section(
                "dodicesima", d["titolo"], f"Cuspide in {chart.twelfth['sign'].capitalize()}", paragraphs,
            ))

        if chart.retrograde:
            d = self._data["retrogradi"]
            names = [NAMES[k] for k in chart.retrograde]
            paragraphs = [f"{NAMES[k]}: {d['pianeti'][k]}" for k in chart.retrograde]
            out.append(Section("retrogradi", d["titolo"], ", ".join(names), paragraphs))

        if chart.node_aspects:
            d = self._data["aspetti_nodi"]
            labels = [
                f"{NAMES[a.planet]} sul {'Nodo Nord' if a.node == 'nodo_nord' else 'Nodo Sud'}"
                for a in chart.node_aspects
            ]
            paragraphs = [f"{lab}: {d['pianeti'][a.planet]}" for lab, a in zip(labels, chart.node_aspects)]
            out.append(Section("aspetti_nodi", d["titolo"], ", ".join(labels), paragraphs))
        return out
