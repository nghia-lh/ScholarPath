
import { useState } from "react";
import "./Qualifications.css";

export type LanguageCertificate = {
  id: string;
  certificate: string;
  score: string;
  test_year: string;
  test_date?: string;
  test_centre?: string;
  retake_date?: string;
  reading?: string;
  listening?: string;
  speaking?: string;
  writing?: string;
};

export type AcademicTest = {
  id: string;
  exam: string;
  score: string;
  test_year: string;
  test_date?: string;
};

type Props = {
  languageCertificates: LanguageCertificate[];
  academicTests: AcademicTest[];
  onLanguageChange: (items: LanguageCertificate[]) => void;
  onAcademicChange: (items: AcademicTest[]) => void;
};

export const LANGUAGE_OPTIONS = [
  "IELTS Academic",
  "IELTS Academic One Skill Retake",
  "IELTS General Training",
  "TOEFL iBT",
  "TOEIC Listening & Reading",
  "TOEIC Speaking & Writing",
  "PTE Academic",
  "Duolingo English Test",
  "Cambridge C1 Advanced",
  "Cambridge C2 Proficiency",
  "JLPT",
  "TOPIK",
  "TestDaF",
  "Goethe-Zertifikat",
  "DELF",
  "DALF",
  "Other",
];

export const ACADEMIC_OPTIONS = [
  "SAT",
  "ACT",
  "GRE General",
  "GRE Subject",
  "GMAT",
  "Other",
];

let idCounter = 0;

function newId(): string {
  idCounter += 1;
  return `qualification-${Date.now()}-${idCounter}`;
}

export function emptyLanguageCertificate(): LanguageCertificate {
  return {
    id: newId(),
    certificate: "IELTS Academic",
    score: "",
    test_year: "",
    test_date: "",
  };
}

export function emptyAcademicTest(): AcademicTest {
  return {
    id: newId(),
    exam: "SAT",
    score: "",
    test_year: "",
    test_date: "",
  };
}

function TrashIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 6h18" />
      <path d="M8 6V4h8v2" />
      <path d="M5 6l1 14h12l1-14" />
      <path d="M10 10v6M14 10v6" />
    </svg>
  );
}

export default function Qualifications({
  languageCertificates,
  academicTests,
  onLanguageChange,
  onAcademicChange,
}: Props) {
  const [showHelp, setShowHelp] = useState(false);

  function updateLanguage(
    id: string,
    key: keyof LanguageCertificate,
    value: string
  ) {
    onLanguageChange(
      languageCertificates.map((item) =>
        item.id === id
          ? {
              ...item,
              [key]: value,
              ...(key === "certificate" ? { score: "", reading: "", listening: "", speaking: "", writing: "", test_centre: "", retake_date: "" } : {}),
            }
          : item
      )
    );
  }

  function updateAcademic(
    id: string,
    key: keyof AcademicTest,
    value: string
  ) {
    onAcademicChange(
      academicTests.map((item) =>
        item.id === id
          ? {
              ...item,
              [key]: value,
              ...(key === "exam" ? { score: "" } : {}),
            }
          : item
      )
    );
  }

  return (
    <section className="sp-qualifications">
      <div className="sp-qualifications-heading">
        <h3>Language Proficiency</h3>
        <p>
          Add language qualifications you already have.
          All certificates are optional unless required by
          a specific opportunity.
        </p>
      </div>

      <div className="sp-qualifications-stack">
        {languageCertificates.map((item, index) => (
          <div
            className="sp-qualification-card"
            key={item.id}
          >
            <div className="sp-qualification-card-heading">
              <h4>Language certificate {index + 1}</h4>

              <button
                type="button"
                className="sp-qualification-remove"
                aria-label={`Remove language certificate ${index + 1}`}
                onClick={() =>
                  onLanguageChange(
                    languageCertificates.filter(
                      (record) => record.id !== item.id
                    )
                  )
                }
              >
                <TrashIcon />
              </button>
            </div>

            <div className="sp-qualification-fields">
              <label>
                Certificate
                <select
                  value={item.certificate}
                  onChange={(event) =>
                    updateLanguage(
                      item.id,
                      "certificate",
                      event.target.value
                    )
                  }
                >
                  {LANGUAGE_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Score / Level
                <input
                  type="text"
                  value={item.score}
                  onChange={(event) =>
                    updateLanguage(
                      item.id,
                      "score",
                      event.target.value
                    )
                  }
                  placeholder={
                    ["IELTS Academic", "IELTS Academic One Skill Retake"].includes(item.certificate)
                      ? "e.g. 7.5"
                      : item.certificate === "JLPT"
                        ? "e.g. N2"
                        : "Enter score or level"
                  }
                />
              </label>

              {["IELTS Academic", "IELTS Academic One Skill Retake", "TOEFL iBT", "PTE Academic", "Cambridge C1 Advanced"].includes(item.certificate) &&
                (["reading", "listening", "speaking", "writing"] as const).map((skill) => (
                  <label key={skill}>
                    {skill[0].toUpperCase() + skill.slice(1)} (optional)
                    <input type="text" inputMode="decimal" value={item[skill] ?? ""}
                      onChange={(event) => updateLanguage(item.id, skill, event.target.value)} />
                  </label>
                ))}
              {item.certificate === "TOEFL iBT" && <p>Enter scores on the scale used on your certificate and the exact test date; no scale conversion is assumed.</p>}
              {["IELTS Academic", "IELTS Academic One Skill Retake", "TOEFL iBT", "PTE Academic", "Cambridge C1 Advanced"].includes(item.certificate) && <label>
                Test format (Monash research check, optional)
                <select value={item.test_centre || ""} onChange={e => updateLanguage(item.id, "test_centre", e.target.value)}>
                  <option value="">Unknown</option><option value="official_centre">Official test centre</option><option value="home_or_online">Home-based / online</option>
                </select>
              </label>}
              <label>
                Test year
                <input
                  type="number"
                  min="1950"
                  max="2100"
                  step="1"
                  value={item.test_year}
                  onChange={(event) =>
                    updateLanguage(
                      item.id,
                      "test_year",
                      event.target.value
                    )
                  }
                  placeholder="e.g. 2026"
                />
              </label>
              <label>
                {item.certificate === "IELTS Academic One Skill Retake" ? "Original four-skill test date (optional)" : "Exact test date (optional)"}
                <input
                  type="date"
                  value={item.test_date || ""}
                  onChange={(event) =>
                    updateLanguage(item.id, "test_date", event.target.value)
                  }
                />
              </label>
              {item.certificate === "IELTS Academic One Skill Retake" && <>
                <label>One Skill Retake date (optional)
                  <input type="date" value={item.retake_date ?? ""} onChange={e => updateLanguage(item.id, "retake_date", e.target.value)}/>
                </label>
                <p>Enter the overall and all four skills exactly as shown on the updated Academic report. The test year/date refer to the original full test. Do not combine separate reports.</p>
              </>}
            </div>
          </div>
        ))}
      </div>

      <button
        type="button"
        className="sp-qualification-add"
        onClick={() =>
          onLanguageChange([
            ...languageCertificates,
            emptyLanguageCertificate(),
          ])
        }
      >
        <span aria-hidden="true">＋</span>
        Add Language Certificate
      </button>

      <div className="sp-qualifications-divider" />

      <div className="sp-qualifications-heading">
        <h3>Academic Standardized Tests</h3>
        <p>
          Add SAT, ACT, GRE, GMAT or other academic
          test results if available.
        </p>
      </div>

      <div className="sp-qualifications-stack">
        {academicTests.map((item, index) => (
          <div
            className="sp-qualification-card"
            key={item.id}
          >
            <div className="sp-qualification-card-heading">
              <h4>Academic test {index + 1}</h4>

              <button
                type="button"
                className="sp-qualification-remove"
                aria-label={`Remove academic test ${index + 1}`}
                onClick={() =>
                  onAcademicChange(
                    academicTests.filter(
                      (record) => record.id !== item.id
                    )
                  )
                }
              >
                <TrashIcon />
              </button>
            </div>

            <div className="sp-qualification-fields">
              <label>
                Exam
                <select
                  value={item.exam}
                  onChange={(event) =>
                    updateAcademic(
                      item.id,
                      "exam",
                      event.target.value
                    )
                  }
                >
                  {ACADEMIC_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Score
                <input
                  type="text"
                  value={item.score}
                  onChange={(event) =>
                    updateAcademic(
                      item.id,
                      "score",
                      event.target.value
                    )
                  }
                  placeholder={
                    item.exam === "SAT"
                      ? "e.g. 1500"
                      : "Enter score"
                  }
                />
              </label>

              <label>
                Test year
                <input
                  type="number"
                  min="1950"
                  max="2100"
                  step="1"
                  value={item.test_year}
                  onChange={(event) =>
                    updateAcademic(
                      item.id,
                      "test_year",
                      event.target.value
                    )
                  }
                  placeholder="e.g. 2026"
                />
              </label>
              <label>
                Exact test date (optional)
                <input
                  type="date"
                  value={item.test_date || ""}
                  onChange={(event) =>
                    updateAcademic(item.id, "test_date", event.target.value)
                  }
                />
              </label>
            </div>
          </div>
        ))}
      </div>

      <button
        type="button"
        className="sp-qualification-add"
        onClick={() =>
          onAcademicChange([
            ...academicTests,
            emptyAcademicTest(),
          ])
        }
      >
        <span aria-hidden="true">＋</span>
        Add Academic Test
      </button>

      <button
        type="button"
        className="sp-qualification-help-toggle"
        onClick={() => setShowHelp((value) => !value)}
        aria-expanded={showHelp}
      >
        {showHelp
          ? "Hide qualification guidance"
          : "How are qualifications assessed?"}
      </button>

      {showHelp && (
        <div className="sp-qualification-guidance">
          <p>
            Language tests and academic aptitude tests
            are assessed separately.
          </p>
          <p>
            SAT, ACT, GRE and GMAT are not automatically
            accepted as IELTS or TOEFL alternatives.
          </p>
          <p>
            Missing certificates do not establish
            ineligibility. ScholarPath must check the
            official rules, accepted alternatives and
            exemptions for each opportunity.
          </p>
        </div>
      )}
    </section>
  );
}
