export type GeographicOpportunity = {
  country?: string;
  countries?: string[];
};

export type DegreeOpportunity = {
  id?: string;
  eligible_degree_levels?: string[];
};

const SCOPE_LABELS = new Set([
  "multiple countries",
  "multiple destinations",
  "international",
  "global",
  "worldwide",
]);

export function normalizeCountry(value: string): string {
  return value.trim().toLocaleLowerCase("en");
}

export function isGeographicScopeLabel(value: string): boolean {
  return SCOPE_LABELS.has(normalizeCountry(value));
}

export function countryMatches(
  country: string | undefined,
  selectedCountries: string[]
): boolean {
  if (selectedCountries.length === 0) return true;
  if (!country) return false;

  return selectedCountries.some(
    (selected) =>
      normalizeCountry(selected) === normalizeCountry(country)
  );
}

/**
 * A scholarship with unknown or multinational scope remains
 * a provisional discovery candidate.
 *
 * This does NOT mean funding is confirmed in a selected country.
 */
export function scholarshipCountryMatches(
  scholarship: GeographicOpportunity,
  selectedCountries: string[]
): boolean {
  if (selectedCountries.length === 0) return true;

  const scopes = [
    ...(scholarship.countries ?? []),
    ...(scholarship.country ? [scholarship.country] : []),
  ];

  if (scopes.length === 0) return true;

  if (scopes.some(isGeographicScopeLabel)) return true;

  return scopes.some((country) =>
    countryMatches(country, selectedCountries)
  );
}

/**
 * Filter scholarships by a known degree restriction.
 *
 * Missing degree-level information is not proof of
 * incompatibility, so the scholarship is retained.
 */
// Discovery metadata only: the released source-reviewed degree routes are
// more specific than the legacy generic catalog label "master".
const RELEASED_DEGREE_SCOPE: Record<string, string[]> = {
  monash_international_merit_undergraduate: ["bachelor"],
  deakin_international_excellence: ["bachelor", "master"],
  griffith_international_academic_merit: ["bachelor", "master"],
  griffith_vice_chancellor_international: ["bachelor", "master"],
  unsw_international_student_award: ["bachelor", "master"],
  unsw_international_scientia_coursework: ["bachelor", "master"],
  bristol_think_big_scholarship: ["bachelor", "master", "research_master"],
  maastricht_nl_high_potential_scholarship: ["master", "research_master"],
  griffith_guiprs: ["research_master", "phd"],
  griffith_guprs: ["research_master", "phd"],
};
export function discoveryDegreeLevels(scholarship: DegreeOpportunity): string[] {
  return (scholarship.id && Object.hasOwn(RELEASED_DEGREE_SCOPE,scholarship.id) ? RELEASED_DEGREE_SCOPE[scholarship.id] : scholarship.eligible_degree_levels) ?? [];
}
export function scholarshipDegreeMatches(
  scholarship: DegreeOpportunity,
  degreeLevel: string
): boolean {
  if (!degreeLevel) return true;

  const levels = discoveryDegreeLevels(scholarship);

  if (!levels || levels.length === 0) return true;

  return levels.includes(degreeLevel) || (degreeLevel === "research_master" && !Object.hasOwn(RELEASED_DEGREE_SCOPE,scholarship.id ?? "") && levels.includes("master"));
}

/**
 * Flag scholarships whose geographical coverage
 * still needs to be verified for selected countries.
 */
export function scholarshipGeographyUncertain(
  scholarship: GeographicOpportunity,
  selectedCountries: string[]
): boolean {
  if (selectedCountries.length === 0) return false;

  const scopes = [
    ...(scholarship.countries ?? []),
    ...(scholarship.country ? [scholarship.country] : []),
  ];

  return (
    scopes.length === 0 ||
    scopes.some(isGeographicScopeLabel)
  );
}
