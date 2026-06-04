import json
import unicodedata
from pathlib import Path
from config.settings import PLACES_GAZETTEER, UNKNOWN_PLACES_CSV


def load_gazetteer():
    if not Path(PLACES_GAZETTEER).exists():
        return {}

    with open(PLACES_GAZETTEER, "r", encoding="utf-8") as f:
        return json.load(f)



def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )

def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = strip_accents(text)
    return " ".join(text.split())


def find_place(text: str, gazetteer: dict):
    text = normalize_text(text)

    matches = []

    for _, data in gazetteer.items():
        for alias in data["aliases"]:
            alias_norm = normalize_text(alias)
            if alias_norm in text:
                matches.append({
                    "place": data["canonical"],
                    "area": data["area"],
                    "alias": alias_norm,
                    "length": len(alias_norm)
                })

    if not matches:
        return {
            "place": "unknown",
            "area": "unknown",
            "matched_alias": None
        }

    best = sorted(matches, key=lambda x: x["length"], reverse=True)[0]

    return {
        "place": best["place"],
        "area": best["area"],
        "matched_alias": best["alias"]
    }


def append_unknown_place(raw_place: str, sample_title: str, site: str, url: str):
    path = Path(UNKNOWN_PLACES_CSV)
    path.parent.mkdir(parents=True, exist_ok=True)

    if not path.exists():
        with open(path, "w", encoding="utf-8") as f:
            f.write("raw_place,sample_title,site,url\n")

    row = f"\"{raw_place}\",\"{sample_title}\",\"{site}\",\"{url}\"\n"

    with open(path, "a", encoding="utf-8") as f:
        f.write(row)