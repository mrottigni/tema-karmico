"""Scarica i dati GeoNames in backend/data/geonames/ (cartella ignorata da git).

Scarica cities1000.zip, admin1CodesASCII.txt, admin2Codes.txt e alternateNamesV2.zip; dell'ultimo,
molto grande, estrae in streaming solo le righe in italiano (alt_it.txt).
"""
import io
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://download.geonames.org/export/dump/"
OUT = Path(__file__).resolve().parents[1] / "data" / "geonames"


def download(name: str) -> Path:
    dest = OUT / name
    print(f"scarico {name} ...")
    urllib.request.urlretrieve(BASE + name, dest)
    return dest


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cities_zip = download("cities1000.zip")
    with zipfile.ZipFile(cities_zip) as z:
        z.extract("cities1000.txt", OUT)
    cities_zip.unlink()
    download("admin1CodesASCII.txt")
    download("admin2Codes.txt")

    alt_zip = download("alternateNamesV2.zip")
    n = 0
    with zipfile.ZipFile(alt_zip) as z, z.open("alternateNamesV2.txt") as src, \
            open(OUT / "alt_it.txt", "w", encoding="utf-8", newline="\n") as dst:
        for line in io.TextIOWrapper(src, encoding="utf-8", newline=""):
            if line.split("\t", 3)[2:3] == ["it"]:
                dst.write(line)
                n += 1
    alt_zip.unlink()
    print(f"alt_it.txt: {n} righe")


if __name__ == "__main__":
    main()
