"""Scarica i file Swiss Ephemeris (1800-2400) in backend/data/ephe/ (cartella ignorata da git).

sepl_18: pianeti; semo_18: Luna; seas_18: asteroidi (Chirone).
"""
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/aloistr/swisseph/master/ephe/"
FILES = ("sepl_18.se1", "semo_18.se1", "seas_18.se1")
OUT = Path(__file__).resolve().parents[1] / "data" / "ephe"


def download(name: str) -> None:
    dest = OUT / name
    tmp = OUT / (name + ".part")
    print(f"scarico {name} ...")
    with urllib.request.urlopen(BASE + name, timeout=60) as resp, open(tmp, "wb") as f:
        while chunk := resp.read(1 << 16):
            f.write(chunk)
    tmp.replace(dest)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        download(name)
    print("fatto")


if __name__ == "__main__":
    main()
