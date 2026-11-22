
import type { AcademicField } from
  "../components/AcademicBackground";

export type DiscoverableProgram = {
  id: string;
  program_name?: string;
  university?: string;
  country?: string;
  degree_level?: string;
  field?: string;
  fields?: string[];
};

type DiscoveryOptions = {
  country: string;
  degreeLevel: string;
  targetFieldId: string;
  academicFields: AcademicField[];
};

function normalize(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function containsWholeTerm(
  text: string,
  term: string
): boolean {
  const normalizedTerm = normalize(term);

  if (!normalizedTerm) {
    return false;
  }

  return ` ${normalize(text)} `.includes(
    ` ${normalizedTerm} `
  );
}

export function matchesTargetField(
  program: DiscoverableProgram,
  targetFieldId: string,
  fields: AcademicField[]
): boolean {
  // No field filter or an unmapped field.
  if (!targetFieldId || targetFieldId === "other") {
    return true;
  }

  const selectedField = fields.find(
    (field) => field.id === targetFieldId
  );

  if (!selectedField) {
    return false;
  }

  // Match exact catalog taxonomy IDs where available.
  const catalogIds = [
    program.field,
    ...(program.fields ?? []),
  ].filter((value): value is string => Boolean(value));

  if (catalogIds.includes(targetFieldId)) {
    return true;
  }

  // Also support discovery aliases, e.g.
  // Artificial Intelligence -> Machine Learning.
  const searchableText = [
    program.program_name ?? "",
    program.field ?? "",
    ...(program.fields ?? []),
  ].join(" ");

  return selectedField.discovery_terms.some((term) =>
    containsWholeTerm(searchableText, term)
  );
}

export function discoverPrograms<T extends DiscoverableProgram>(
  programs: T[],
  options: DiscoveryOptions
): T[] {
  return programs.filter((program) => {
    const countryMatches =
      !options.country ||
      program.country === options.country;

    const degreeMatches =
      !options.degreeLevel ||
      program.degree_level === options.degreeLevel;

    const fieldMatches = matchesTargetField(
      program,
      options.targetFieldId,
      options.academicFields
    );

    return countryMatches && degreeMatches && fieldMatches;
  });
}
