
"""
ScholarPath — Academic Fields Catalog

This module provides a controlled academic-field taxonomy
for program discovery.

IMPORTANT:
- Discovery terms are NOT admission eligibility rules.
- Previous fields must NOT exclude programs during discovery.
- Academic prerequisites require verified program-specific rules.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["Academic Fields"])

ACADEMIC_FIELDS = [
    {
        "id": "computer_science",
        "name": "Computer Science",
        "discovery_terms": [
            "computer science",
            "computing",
            "informatics",
        ],
    },
    {
        "id": "artificial_intelligence",
        "name": "Artificial Intelligence",
        "discovery_terms": [
            "artificial intelligence",
            "machine learning",
            "deep learning",
            "AI",
        ],
    },
    {
        "id": "machine_learning",
        "name": "Machine Learning",
        "discovery_terms": [
            "machine learning",
            "deep learning",
        ],
    },
    {
        "id": "data_science",
        "name": "Data Science",
        "discovery_terms": [
            "data science",
            "data analytics",
        ],
    },
    {
        "id": "software_engineering",
        "name": "Software Engineering",
        "discovery_terms": [
            "software engineering",
            "software development",
        ],
    },
    {
        "id": "cybersecurity",
        "name": "Cybersecurity",
        "discovery_terms": [
            "cybersecurity",
            "cyber security",
            "information security",
            "computer security",
        ],
    },
    {
        "id": "information_technology",
        "name": "Information Technology",
        "discovery_terms": [
            "information technology",
            "IT",
            "information systems",
        ],
    },
    {
        "id": "mathematics",
        "name": "Mathematics",
        "discovery_terms": [
            "mathematics",
            "applied mathematics",
        ],
    },
    {
        "id": "statistics",
        "name": "Statistics",
        "discovery_terms": [
            "statistics",
            "statistical science",
        ],
    },
    {
        "id": "electrical_engineering",
        "name": "Electrical Engineering",
        "discovery_terms": [
            "electrical engineering",
            "electronic engineering",
        ],
    },
    {
        "id": "business_administration",
        "name": "Business Administration",
        "discovery_terms": [
            "business administration",
            "business management",
        ],
    },
    {
        "id": "other",
        "name": "Other / Not Listed",
        "discovery_terms": [],
    },
]


@router.get("/academic-fields")
def get_academic_fields():
    return {
        "fields": ACADEMIC_FIELDS,
        "count": len(ACADEMIC_FIELDS),
    }
