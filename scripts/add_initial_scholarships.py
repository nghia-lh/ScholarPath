
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "verified"

SCHOLARSHIPS = [
    {
        "id": "mext_undergraduate",
        "name": "Japanese Government MEXT Undergraduate Scholarship",
        "provider": "Government of Japan (MEXT)",
        "country": "Japan",
        "countries": ["Japan"],
        "funding_type": "government_scholarship",
        "eligible_degree_levels": ["bachelor"],
        "fields": ["multiple_fields"],
        "source_ids": ["src_mext"],
        "verification": {
            "status": "program_existence_verified",
            "eligibility_automation_ready": False
        }
    },
    {
        "id": "gks_undergraduate",
        "name": "Global Korea Scholarship - Undergraduate",
        "provider": "Government of South Korea",
        "country": "South Korea",
        "countries": ["South Korea"],
        "funding_type": "government_scholarship",
        "eligible_degree_levels": ["bachelor"],
        "fields": ["multiple_fields"],
        "source_ids": ["src_gks"],
        "verification": {
            "status": "program_existence_verified",
            "eligibility_automation_ready": False
        }
    },
    {
        "id": "gks_graduate",
        "name": "Global Korea Scholarship - Graduate",
        "provider": "Government of South Korea",
        "country": "South Korea",
        "countries": ["South Korea"],
        "funding_type": "government_scholarship",
        "eligible_degree_levels": ["master", "phd"],
        "fields": ["multiple_fields"],
        "source_ids": ["src_gks"],
        "verification": {
            "status": "program_existence_verified",
            "eligibility_automation_ready": False
        }
    },
    {
        "id": "daad_master_studies",
        "name": "DAAD Study Scholarships - Master Studies",
        "provider": "DAAD",
        "country": "Germany",
        "countries": ["Germany"],
        "funding_type": "government_supported_scholarship",
        "eligible_degree_levels": ["master"],
        "fields": ["multiple_fields"],
        "source_ids": ["src_daad_master"],
        "verification": {
            "status": "program_existence_verified",
            "eligibility_automation_ready": False
        }
    },
    {
        "id": "erasmus_mundus_joint_masters",
        "name": "Erasmus Mundus Joint Masters Scholarships",
        "provider": "European Union",
        "country": "Multiple countries",
        "countries": ["Multiple countries"],
        "funding_type": "international_scholarship",
        "eligible_degree_levels": ["master"],
        "fields": ["multiple_fields"],
        "source_ids": ["src_erasmus"],
        "verification": {
            "status": "program_existence_verified",
            "eligibility_automation_ready": False
        }
    }
]

SOURCES = [
    {
        "source_id": "src_mext",
        "source_type": "official_government",
        "url": "https://www.studyinjapan.go.jp/en/planning/scholarships/mext-scholarships/"
    },
    {
        "source_id": "src_gks",
        "source_type": "official_government",
        "url": "https://www.studyinkorea.go.kr/graduate/plan/scholarship.do?tab=etc-tab1"
    },
    {
        "source_id": "src_daad_master",
        "source_type": "official_scholarship_provider",
        "url": "https://www2.daad.de/deutschland/stipendium/datenbank/en/21148-scholarship-database/?detail=50026200"
    },
    {
        "source_id": "src_erasmus",
        "source_type": "official_european_union",
        "url": "https://erasmus-plus.ec.europa.eu/opportunities/individuals/students/erasmus-mundus-joint-masters"
    }
]


def add_unique(filename: str, new_items: list[dict]):
    path = DATA_DIR / filename
    existing = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(existing, list):
        raise ValueError(f"{filename} must contain a JSON list")

    def item_key(item):
        return item.get("id") or item.get("source_id")

    existing_ids = {item_key(item) for item in existing}
    added = 0

    for item in new_items:
        key = item_key(item)

        if key not in existing_ids:
            existing.append(item)
            existing_ids.add(key)
            added += 1

    path.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print(f"{filename}: added={added}, total={len(existing)}")


if __name__ == "__main__":
    add_unique("scholarships.json", SCHOLARSHIPS)
    add_unique("sources.json", SOURCES)
