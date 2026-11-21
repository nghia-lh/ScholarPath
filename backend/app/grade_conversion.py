
from __future__ import annotations

import math
from typing import Any


SOURCE_URL = (
    "https://www.tum.de/en/studies/application/"
    "application-info-portal/"
    "grade-conversion-formula-for-grades-earned-outside-germany"
)


def convert_to_german_grade(
    student_grade: float,
    maximum_grade: float,
    minimum_passing_grade: float,
) -> dict[str, Any]:
    """Estimate a German grade using the Modified Bavarian Formula.

    This conversion is non-binding and must not be treated as
    an official university admission decision.
    """

    values = [
        student_grade,
        maximum_grade,
        minimum_passing_grade,
    ]

    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        for value in values
    ):
        raise ValueError("All grades must be finite numbers.")

    if not 0 <= minimum_passing_grade < maximum_grade:
        raise ValueError(
            "The minimum passing grade must be non-negative "
            "and lower than the maximum grade."
        )

    if not minimum_passing_grade <= student_grade <= maximum_grade:
        raise ValueError(
            "The student grade must be between the minimum "
            "passing grade and the maximum grade."
        )

    german_grade = 1.0 + 3.0 * (
        (maximum_grade - student_grade)
        / (maximum_grade - minimum_passing_grade)
    )

    return {
        "original_grade": student_grade,
        "maximum_grade": maximum_grade,
        "minimum_passing_grade": minimum_passing_grade,
        "german_grade": round(german_grade, 2),
        "raw_german_grade": german_grade,
        "method": "modified_bavarian_formula",
        "status": "estimated_non_binding",
        "official_conversion": False,
        "source_url": SOURCE_URL,
        "note": (
            "This is an approximate conversion only. "
            "The university may apply different grading rules "
            "or determine an official grade during admission."
        ),
    }
