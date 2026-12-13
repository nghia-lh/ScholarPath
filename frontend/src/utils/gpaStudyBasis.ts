/** Translate declared education facts to the existing reference API contract.
 * This is not eligibility reasoning: never infer recognised study from GPA,
 * target degree, or the presence of an unrelated academic-history record. */
export const GPA_STUDY_OPTIONS = [
  {value: "completed_degree", label: "Completed recognised Bachelor's degree or higher"},
  {value: "full_time_year", label: "At least one recognised full-time graded year"},
  {value: "other", label: "Less than one year / other study"},
] as const;

export function officialGpaQualification(level: unknown, completed: unknown): "tertiary" | "secondary" | null {
  if (level === "secondary") return "secondary";
  if (level === "university" && (completed === "completed_degree" || completed === "full_time_year")) return "tertiary";
  return null;
}
