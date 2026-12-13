// Presentation-only scenario controls. The backend and SWI-Prolog remain authoritative.
const common = [
  { value: "is_full_time_study", label: "Full-time study" },
  { value: "gpa", label: "GPA (same profile scale)" },
  { value: "ielts", label: "IELTS Academic (existing record only)" },
];
const specific = [
  { value: "is_transfer_applicant", label: "NUS: transfer applicant", ids: ["nus_international_undergraduate", "nus_asean_undergraduate", "nus_science_technology_undergraduate"] },
  { value: "is_nus_melbourne_dvm_concurrent_route", label: "NUS–Melbourne DVM route", ids: ["nus_international_undergraduate", "nus_asean_undergraduate"] },
  { value: "has_nus_research_upper_honours_or_equivalent", label: "NUS Research: official honours equivalence", ids: ["nus_research_scholarship"] },
  { value: "has_nus_asean_official_upper_honours_or_equivalent", label: "NUS ASEAN: official honours equivalence", ids: ["nus_asean_research_scholarship"] },
  { value: "has_deferred_graduate_offer", label: "Oxford: deferred graduate offer", ids: ["oxford_clarendon_scholarship"] },
  { value: "is_continuing_same_degree", label: "Oxford: continuing same degree", ids: ["oxford_clarendon_scholarship"] },
  { value: "meets_monash_mgs_english_proficiency", label: "Monash: meets English requirement", ids: ["monash_graduate_scholarship"] },
  { value: "meets_melbourne_research_course_entry_requirements", label: "Melbourne: meets course entry requirements", ids: ["melbourne_graduate_research_2026_review"] },
];
export function detailWhatIfOptions(id: string | null, scope: "selected" | "catalog") {
  return [...common, ...specific.filter(o => scope === "catalog" || (id !== null && o.ids.includes(id))).map(({value,label}) => ({value,label}))];
}
