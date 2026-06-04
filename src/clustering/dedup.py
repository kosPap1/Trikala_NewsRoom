from __future__ import annotations

import re
from collections import Counter

import pandas as pd
from rapidfuzz import fuzz

from config.settings import CLUSTERED_ARTICLES_CSV, NORMALIZED_ARTICLES_CSV
from src.utils.text import normalize_text


HIGH_VALUE_WORDS = {
    "τροχαιο",
    "συγκρουση",
    "ανατροπη",
    "φωτια",
    "πυρκαγια",
    "συλληψη",
    "συνεληφθη",
    "κηδεια",
    "εφυγε",
    "εκδηλωση",
    "πανηγυριζει",
    "κουρετας",
    "αγοραστος",
    "δημος",
    "μετεωρα",
    "πυλη",
    "φαρκαδονα",
    "τρικαλα",
    "καλαμπακα",
    "νοσοκομειο",
}

STOPWORDS = {
    "και",
    "στο",
    "στη",
    "στην",
    "στον",
    "με",
    "για",
    "απο",
    "των",
    "του",
    "της",
    "τα",
    "το",
    "τον",
    "την",
    "οι",
    "σε",
    "που",
    "πως",
    "οτι",
}


def clean_value(value) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def tokenize_title(title: str) -> list[str]:
    words = re.findall(r"[a-zA-Zα-ωάέήίόύώϊϋΐΰ]+", normalize_text(title))
    return [word for word in words if len(word) > 2 and word not in STOPWORDS]


def strong_token_overlap(tokens_a: list[str], tokens_b: list[str]) -> int:
    overlap = set(tokens_a) & set(tokens_b)
    return len([word for word in overlap if word in HIGH_VALUE_WORDS or len(word) >= 6])


def incident_family_key(title: str, excerpt: str) -> str:
    text = normalize_text(f"{title} | {excerpt}")

    if any(term in text for term in ["πυροβολ", "οικογενειακη τραγωδια", "νεκρος ηλικιωμενος", "αδελφο"]):
        if any(term in text for term in ["τρικαλα", "τρικαλινο", "82χρο", "86χρο"]):
            return "trikala_fatal_family_shooting"

    if "απατη" in text and any(term in text for term in ["whatsapp", "μηνυμα", "μηνυματα"]):
        return "whatsapp_fraud_warning"

    if any(term in text for term in ["δραπετ", "απεδρα", "βαρυποιν", "κρατουμεν"]):
        if any(term in text for term in ["φυλακ", "νοσοκομειο τρικαλ", "νοσοκομειο"]):
            return "escape_trikala_hospital_prison"

    if any(term in text for term in ["επιχειρηση", "ερευνα", "ελεγχ"]) and "φυλακ" in text:
        return "escape_trikala_hospital_prison"

    if "μυλο ματσοπουλου" in text or "μυλος ματσοπουλου" in text:
        if any(term in text for term in ["τροχαι", "συγκρουσ", "ανατροπ", "μηχανακι", "παρεσυρ"]):
            return "mylos_matsopoulou_traffic_incident"

    return ""


def same_location(row_a: pd.Series, row_b: pd.Series) -> bool:
    loc_a = clean_value(row_a.get("location", "")).lower()
    loc_b = clean_value(row_b.get("location", "")).lower()
    if loc_a != "unknown" and loc_a and loc_a == loc_b:
        return True

    place_a = clean_value(row_a.get("place", "")).lower()
    place_b = clean_value(row_b.get("place", "")).lower()
    return place_a != "unknown" and place_a and place_a == place_b


def same_story_family(row_a: pd.Series, row_b: pd.Series) -> bool:
    type_a = clean_value(row_a.get("story_type", "")).lower()
    type_b = clean_value(row_b.get("story_type", "")).lower()
    cat_a = clean_value(row_a.get("normalized_category", "")).lower()
    cat_b = clean_value(row_b.get("normalized_category", "")).lower()

    if type_a == type_b or cat_a == cat_b:
        return True
    return type_a in {"report", "event", "service"} and type_b in {"report", "event", "service"}


def should_merge(row_a: pd.Series, row_b: pd.Series) -> bool:
    title_a = clean_value(row_a.get("title_clean", "") or row_a.get("title", ""))
    title_b = clean_value(row_b.get("title_clean", "") or row_b.get("title", ""))

    if not title_a or not title_b:
        return False

    family_a = incident_family_key(title_a, clean_value(row_a.get("excerpt", "")))
    family_b = incident_family_key(title_b, clean_value(row_b.get("excerpt", "")))
    if family_a and family_a == family_b:
        return True

    sim = fuzz.token_set_ratio(title_a, title_b)
    tokens_a = tokenize_title(title_a)
    tokens_b = tokenize_title(title_b)
    overlap = strong_token_overlap(tokens_a, tokens_b)

    same_geo = same_location(row_a, row_b)
    same_family = same_story_family(row_a, row_b)

    if sim >= 88:
        return True
    if sim >= 78 and same_geo and overlap >= 1:
        return True
    if sim >= 72 and same_geo and same_family and overlap >= 2:
        return True
    if same_geo and same_family and overlap >= 3:
        return True

    return False


def cluster_articles(df: pd.DataFrame) -> pd.DataFrame:
    records = df.to_dict(orient="records")
    parent = list(range(len(records)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        root_left = find(left)
        root_right = find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    buckets: dict[tuple[str, str], list[int]] = {}
    for idx, rec in enumerate(records):
        location = clean_value(rec.get("location", "unknown")).lower() or "unknown"
        category = clean_value(rec.get("normalized_category", "other")).lower() or "other"
        buckets.setdefault((location, category), []).append(idx)

        family = incident_family_key(
            clean_value(rec.get("title_clean", "") or rec.get("title", "")),
            clean_value(rec.get("excerpt", "")),
        )
        if family:
            buckets.setdefault(("incident", family), []).append(idx)

    for indices in buckets.values():
        for pos, i in enumerate(indices):
            row_i = pd.Series(records[i])
            for j in indices[pos + 1:]:
                if should_merge(row_i, pd.Series(records[j])):
                    union(i, j)

    cluster_map = {}
    cluster_ids = []
    for idx in range(len(records)):
        root = find(idx)
        if root not in cluster_map:
            cluster_map[root] = len(cluster_map)
        cluster_ids.append(cluster_map[root])

    out = df.copy()
    out["cluster_id"] = cluster_ids
    sizes = Counter(cluster_ids)
    out["cluster_size"] = out["cluster_id"].map(sizes)
    out["incident_family"] = out.apply(
        lambda row: incident_family_key(row.get("title_clean", ""), row.get("excerpt", "")),
        axis=1,
    )
    return out


def run_dedup() -> pd.DataFrame:
    df = pd.read_csv(NORMALIZED_ARTICLES_CSV)

    for col in ["title_clean", "location", "place", "story_type", "normalized_category", "excerpt"]:
        if col not in df.columns:
            df[col] = ""

    out = cluster_articles(df)
    CLUSTERED_ARTICLES_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(CLUSTERED_ARTICLES_CSV, index=False, encoding="utf-8-sig")

    print(f"[OK] Saved clustered CSV: {CLUSTERED_ARTICLES_CSV}")
    print(f"[OK] Total clusters: {out['cluster_id'].nunique()}")
    print(f"[OK] Largest cluster size: {out['cluster_size'].max() if not out.empty else 0}")

    return out
