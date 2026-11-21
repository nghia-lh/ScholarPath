
import { useEffect, useState } from "react";

type ConversionResult = {
  german_grade: number;
  status: string;
  method: string;
  official_conversion: boolean;
  source_url: string;
  note: string;
};

type Props = {
  country: string;
  grade: string;
  maximumGrade: string;
};

export default function GermanGradeConversion({
  country,
  grade,
  maximumGrade,
}: Props) {
  const [passingGrade, setPassingGrade] = useState("");
  const [result, setResult] = useState<ConversionResult | null>(
    null
  );
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setResult(null);
    setError("");
  }, [grade, maximumGrade, passingGrade, country]);

  if (country.trim().toLowerCase() !== "germany") {
    return null;
  }

  async function calculate() {
    setResult(null);
    setError("");

    if (
      grade.trim() === "" ||
      maximumGrade.trim() === "" ||
      passingGrade.trim() === ""
    ) {
      setError(
        "Enter your GPA and the official minimum passing grade."
      );
      return;
    }

    const body = {
      student_grade: Number(grade),
      maximum_grade: Number(maximumGrade),
      minimum_passing_grade: Number(passingGrade),
    };

    setLoading(true);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/api/grades/convert/germany",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Unable to convert your grade."
        );
      }

      setResult(data as ConversionResult);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Grade conversion failed."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="german-grade-card">
      <div className="german-grade-header">
        <span className="german-grade-icon">DE</span>
        <div>
          <h3>German Grade Conversion</h3>
          <p>
            Estimate your German equivalent grade using the
            Modified Bavarian Formula.
          </p>
        </div>
      </div>

      <div className="german-grade-fields">
        <div className="german-grade-readonly">
          <span>Original GPA</span>
          <strong>
            {grade.trim() || "Not entered"} / {maximumGrade}
          </strong>
        </div>

        <label>
          Minimum Passing Grade
          <input
            type="number"
            min="0"
            max={Number(maximumGrade)}
            step="any"
            value={passingGrade}
            onChange={(event) => {
              setPassingGrade(event.target.value);
            }}
            placeholder="From your university grading policy"
          />
        </label>
      </div>

      <p className="german-grade-help">
        Use the minimum passing grade officially documented
        by your degree-awarding institution. Do not assume it
        is the same for every university.
      </p>

      <button
        type="button"
        className="german-grade-button"
        onClick={() => void calculate()}
        disabled={loading}
      >
        {loading ? "Converting..." : "Calculate German Grade"}
      </button>

      {error && (
        <p className="german-grade-error" role="alert">
          {error}
        </p>
      )}

      {result && (
        <div className="german-grade-result">
          <span>Estimated German Grade</span>
          <strong>{result.german_grade.toFixed(2)}</strong>
          <small>
            German scale: 1.0 is best, 4.0 is the
            minimum passing grade.
          </small>
          <p>
            Estimate only. This is not an official conversion
            or a confirmation of admission eligibility.
          </p>
        </div>
      )}

      <a
        className="german-grade-source"
        href="https://www.tum.de/en/studies/application/application-info-portal/grade-conversion-formula-for-grades-earned-outside-germany"
        target="_blank"
        rel="noopener noreferrer"
      >
        View official TUM grade conversion guidance
      </a>
    </section>
  );
}
