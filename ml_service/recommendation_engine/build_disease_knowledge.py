import hashlib
import html
import json
import re

from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
MEDLINE_FILE = (
    ROOT / "data" / "disease_knowledge"
    / "MedlinePlus" / "extracted"
    / "mplus_topics_2026-12-16.xml"
)
KNOWLEDGE_DIR = ROOT / "recommendation_engine" / "knowledge_base"
REPORT_DIR = ROOT / "reports" / "recommendation"
KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


CONDITIONS = {
    "type2_diabetes": {
        "name": "Type 2 Diabetes",
        "topic": "Diabetes Type 2",
        "aliases": ["diabetes", "type 2 diabetes", "t2dm"],
    },
    "prediabetes": {
        "name": "Prediabetes",
        "topic": "Prediabetes",
        "aliases": ["pre diabetes", "pre-diabetes"],
    },
    "hypertension": {
        "name": "Hypertension",
        "topic": "High Blood Pressure",
        "aliases": ["high blood pressure", "high bp"],
    },
    "masld": {
        "name": "MASLD / Fatty Liver Disease",
        "topic": "Steatotic Liver Disease",
        "aliases": ["fatty liver", "nafld", "masld"],
    },
    "obesity": {
        "name": "Obesity",
        "topic": "Obesity",
        "aliases": ["obese"],
    },
    "high_cholesterol": {
        "name": "High Cholesterol",
        "topic": "Cholesterol",
        "aliases": ["cholesterol", "dyslipidemia", "hyperlipidemia"],
    },
    "cardiovascular_disease": {
        "name": "Cardiovascular Disease",
        "topic": "Heart Diseases",
        "aliases": ["heart disease", "cardiac disease"],
    },
    "anemia": {
        "name": "Anemia",
        "topic": "Anemia",
        "aliases": ["low hemoglobin"],
    },
    "hypothyroidism": {
        "name": "Hypothyroidism",
        "topic": "Hypothyroidism",
        "aliases": ["underactive thyroid"],
    },
    "hyperthyroidism": {
        "name": "Hyperthyroidism",
        "topic": "Hyperthyroidism",
        "aliases": ["overactive thyroid"],
    },
    "pcos": {
        "name": "Polycystic Ovary Syndrome",
        "topic": "Polycystic Ovary Syndrome",
        "aliases": ["pcos", "polycystic ovarian syndrome"],
    },
    "ibs": {
        "name": "Irritable Bowel Syndrome",
        "topic": "Irritable Bowel Syndrome",
        "aliases": ["ibs", "irritable bowel"],
    },
    "chronic_kidney_disease": {
        "name": "Chronic Kidney Disease",
        "topic": "Chronic Kidney Disease",
        "aliases": ["ckd", "kidney disease"],
    },
}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_html(value):
    if not value:
        return ""
    text = html.unescape(value)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_topics():
    xml_text = MEDLINE_FILE.read_bytes().decode("utf-8-sig").lstrip()
    root = ElementTree.fromstring(xml_text)
    topics = {}
    for element in root.iter():
        if element.tag.split("}")[-1] != "health-topic":
            continue
        if element.get("language") != "English":
            continue
        title = element.get("title", "")
        topics[title] = element
    return topics


def build_disease_record(disease_id, config, topic):
    full_summary = topic.find("full-summary")
    summary = clean_html(full_summary.text if full_summary is not None else "")
    return {
        "disease_id": disease_id,
        "disease_name": config["name"],
        "alternative_names": config["aliases"],
        "disease_description": topic.get("meta-desc", ""),
        "general_causes": [],
        "risk_factors": [],
        "common_symptoms": [],
        "source_summary": summary,
        "nutrition_considerations": [],
        "medical_review_requirements": [
            "Individualized nutrition and medical interpretation require qualified review."
        ],
        "source_reference": topic.get("url", ""),
        "source_title": topic.get("title", ""),
        "source_publication_date": topic.get("date-created", ""),
        "evidence_status": "MEDLINEPLUS_GENERAL_INFORMATION_ONLY",
        "review_status": "REQUIRES_CLINICAL_REVIEW",
        "structured_cause_status": "NOT_EXTRACTED",
        "structured_risk_factor_status": "NOT_EXTRACTED",
        "structured_symptom_status": "NOT_EXTRACTED",
        "nutrition_consideration_status": "NO_VERIFIED_GUIDELINE_ADDED",
        "individual_causation_notice": (
            "Do not infer an individual patient's disease cause from dietary habits alone."
        ),
    }


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )


def main():
    topics = parse_topics()
    disease_information = {}
    disease_aliases = {}
    missing = []

    for disease_id, config in CONDITIONS.items():
        topic = topics.get(config["topic"])
        if topic is None:
            missing.append(config["topic"])
            continue
        disease_information[disease_id] = build_disease_record(
            disease_id,
            config,
            topic,
        )
        for alias in [config["name"], *config["aliases"]]:
            disease_aliases[alias.lower()] = disease_id

    write_json(
        KNOWLEDGE_DIR / "disease_information.json",
        disease_information,
    )
    write_json(
        KNOWLEDGE_DIR / "disease_aliases.json",
        disease_aliases,
    )

    report = {
        "project": "NutriCare AI",
        "step": "Disease Knowledge Base",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_file": str(MEDLINE_FILE.relative_to(ROOT)),
        "source_sha256": sha256_file(MEDLINE_FILE),
        "requested_conditions": len(CONDITIONS),
        "created_conditions": len(disease_information),
        "missing_topics": missing,
        "evidence_status": "MEDLINEPLUS_GENERAL_INFORMATION_ONLY",
        "clinical_review_status": "REQUIRED",
        "nutrition_guidelines": "NOT_ADDED",
        "status": (
            "PASS"
            if not missing
            else "REVIEW_REQUIRED"
        ),
    }
    write_json(
        REPORT_DIR / "disease_knowledge_verification.json",
        report,
    )
    print(
        f"Disease knowledge created: {len(disease_information)} "
        f"conditions; missing topics: {missing}"
    )


if __name__ == "__main__":
    main()
