import json
import re

from difflib import SequenceMatcher, get_close_matches


def normalize_food_name(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value).strip().lower()).strip()


def build_catalogue_index(catalogue):
    index = {
        "exact": {},
        "normalized": {},
        "aliases": {},
    }
    for record in catalogue:
        food_id = record.get("food_id")
        name = record.get("food_name", "")
        index["exact"].setdefault(name.strip().lower(), []).append(record)
        normalized = normalize_food_name(name)
        index["normalized"].setdefault(normalized, []).append(record)
        aliases = record.get(
            "food_aliases",
            record.get("aliases", []),
        )
        if isinstance(aliases, str):
            try:
                parsed = json.loads(aliases)
                aliases = parsed if isinstance(parsed, list) else []
            except json.JSONDecodeError:
                aliases = [
                    item.strip()
                    for item in aliases.split(",")
                    if item.strip()
                ]
        for alias in aliases:
            index["aliases"].setdefault(
                normalize_food_name(alias),
                [],
            ).append(record)
        record["_food_id"] = food_id
    return index


def match_food(food_name, catalogue):
    index = build_catalogue_index(catalogue)
    raw = str(food_name).strip().lower()
    normalized = normalize_food_name(food_name)

    exact = index["exact"].get(raw, [])
    if len(exact) == 1:
        return {
            "match_status": "MATCHED",
            "match_method": "exact",
            "food": exact[0],
            "candidates": [],
        }

    normalized_matches = index["normalized"].get(normalized, [])
    if len(normalized_matches) == 1:
        return {
            "match_status": "MATCHED",
            "match_method": "normalized",
            "food": normalized_matches[0],
            "candidates": [],
        }

    alias_matches = index["aliases"].get(normalized, [])
    if len(alias_matches) == 1:
        return {
            "match_status": "MATCHED",
            "match_method": "alias",
            "food": alias_matches[0],
            "candidates": [],
        }

    candidates = []
    known_names = list(index["normalized"].keys())
    fuzzy_names = get_close_matches(normalized, known_names, n=5, cutoff=0.78)
    for candidate_name in fuzzy_names:
        for record in index["normalized"][candidate_name]:
            candidates.append(
                {
                    "food_id": record.get("food_id"),
                    "food_name": record.get("food_name"),
                    "similarity": round(
                        SequenceMatcher(
                            None,
                            normalized,
                            candidate_name,
                        ).ratio(),
                        3,
                    ),
                }
            )

    if candidates:
        return {
            "match_status": "AMBIGUOUS",
            "match_method": "fuzzy_candidates",
            "food": None,
            "candidates": candidates,
        }
    return {
        "match_status": "UNKNOWN",
        "match_method": "none",
        "food": None,
        "candidates": [],
    }
