
import { useMemo, useState } from "react";
import { isGeographicScopeLabel } from "../utils/opportunityFilters";
import "./DestinationPreferences.css";

type Props = {
  availableCountries: string[];
  selectedCountries: string[];
  onChange: (countries: string[]) => void;
};

const FEATURED_COUNTRIES = [
  "Germany",
  "United States",
  "United Kingdom",
  "Canada",
  "Australia",
  "Netherlands",
  "Sweden",
  "Singapore",
  "Japan",
  "South Korea",
];

export default function DestinationPreferences({
  availableCountries,
  selectedCountries,
  onChange,
}: Props) {
  const [showAll, setShowAll] = useState(false);
  const [search, setSearch] = useState("");

  const countries = useMemo(() => {
    const seen = new Set<string>();
    const result: string[] = [];

    for (const country of [
      ...FEATURED_COUNTRIES,
      ...availableCountries,
      ...selectedCountries,
    ]) {
      const key = country.trim().toLowerCase();

      if (
        !key ||
        seen.has(key) ||
        isGeographicScopeLabel(country)
      ) {
        continue;
      }

      seen.add(key);
      result.push(country);
    }

    return result;
  }, [availableCountries, selectedCountries]);

  const featured = countries.filter((country) =>
    FEATURED_COUNTRIES.includes(country)
  );

  const remaining = countries
    .filter((country) => !FEATURED_COUNTRIES.includes(country))
    .sort((a, b) => a.localeCompare(b));

  const keyword = search.trim().toLowerCase();

  const visibleCountries = keyword
    ? countries.filter((country) =>
        country.toLowerCase().includes(keyword)
      )
    : showAll
      ? [...featured, ...remaining]
      : [
          ...featured,
          ...remaining.filter((country) =>
            selectedCountries.includes(country)
          ),
        ];

  function toggleCountry(country: string) {
    if (selectedCountries.includes(country)) {
      onChange(
        selectedCountries.filter((item) => item !== country)
      );
    } else {
      onChange([...selectedCountries, country]);
    }
  }

  const summary =
    selectedCountries.length === 0
      ? "All countries"
      : `${selectedCountries.length} ${
          selectedCountries.length === 1
            ? "country"
            : "countries"
        } selected`;

  return (
    <section
      className="sp-destination-v2"
      aria-labelledby="destination-preferences-heading"
    >
      <div className="sp-destination-v2__top">
        <div>
          <h3 id="destination-preferences-heading">
            Destination Preferences
          </h3>
          <p>Select preferred destinations (optional)</p>
        </div>

        <button
          type="button"
          className="sp-destination-v2__clear"
          onClick={() => onChange([])}
          disabled={selectedCountries.length === 0}
        >
          Clear
        </button>
      </div>

      <div
        className="sp-destination-v2__count"
        aria-live="polite"
      >
        <span aria-hidden="true">◎</span>
        <strong>{summary}</strong>
      </div>

      <div
        className="sp-destination-v2__grid"
        role="group"
        aria-label="Preferred countries"
      >
        {visibleCountries.map((country) => {
          const checked = selectedCountries.includes(country);

          return (
            <label
              key={country}
              className={`sp-destination-v2__choice ${
                checked ? "is-selected" : ""
              }`}
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => toggleCountry(country)}
                aria-label={country}
              />

              <span
                className="sp-destination-v2__circle"
                aria-hidden="true"
              >
                {checked ? "✓" : ""}
              </span>

              <span>{country}</span>
            </label>
          );
        })}
      </div>

      {!keyword && remaining.length > 0 && (
        <button
          type="button"
          className="sp-destination-v2__more"
          onClick={() => setShowAll((value) => !value)}
          aria-expanded={showAll}
        >
          {showAll
            ? "Show fewer countries"
            : `Show more destinations (${remaining.length})`}
        </button>
      )}

      {(showAll || keyword.length > 0) && (
        <label className="sp-destination-v2__search-label">
          Search destinations
          <input
            type="search"
            className="sp-destination-v2__search"
            value={search}
            onChange={(event) =>
              setSearch(event.target.value)
            }
            placeholder="Search countries..."
          />
        </label>
      )}

      {visibleCountries.length === 0 && (
        <p className="sp-destination-v2__empty">
          No countries match your search.
        </p>
      )}

      <p
        className="sp-destination-v2__summary"
        aria-live="polite"
      >
        Search preference:{" "}
        {selectedCountries.length === 0
          ? "All countries."
          : `${selectedCountries.join(", ")}.`}
      </p>
    </section>
  );
}
