
export type AcademicField = {
  id: string;
  name: string;
  discovery_terms: string[];
};

type Props = {
  fields: AcademicField[];
  previousField: string;
  targetField: string;
  loading: boolean;
  onPreviousFieldChange: (value: string) => void;
  onTargetFieldChange: (value: string) => void;
};

export default function AcademicBackground({
  fields,
  previousField,
  targetField,
  loading,
  onPreviousFieldChange,
  onTargetFieldChange,
}: Props) {
  return (
    <section className="academic-background-section">
      <div className="research-header">
        <div>
          <h3>Academic Background & Study Goals</h3>
          <p>
            Tell us what you previously studied and which
            academic field you want to pursue abroad.
          </p>
        </div>
      </div>

      <div className="academic-fields-grid">
        <label>
          Previous Field of Study
          <select
            value={previousField}
            disabled={loading}
            onChange={(event) =>
              onPreviousFieldChange(event.target.value)
            }
          >
            <option value="">
              {loading
                ? "Loading fields..."
                : "Select your previous field"}
            </option>

            {fields.map((field) => (
              <option key={field.id} value={field.id}>
                {field.name}
              </option>
            ))}
          </select>
          <span className="academic-field-help">
            The subject of your previous or current degree.
          </span>
        </label>

        <label>
          Target Field of Study
          <select
            value={targetField}
            disabled={loading}
            onChange={(event) =>
              onTargetFieldChange(event.target.value)
            }
          >
            <option value="">
              {loading ? "Loading fields..." : "All study fields"}
            </option>

            {fields.map((field) => (
              <option key={field.id} value={field.id}>
                {field.name}
              </option>
            ))}
          </select>
          <span className="academic-field-help">
            Used to find university programs related
            to your study goals.
          </span>
        </label>
      </div>

      <div className="academic-background-note">
        <strong>How these fields are used</strong>
        <p>
          Your target field determines program discovery
          results. Your previous field does not exclude
          programs during discovery. Admission prerequisites
          are assessed separately using verified criteria.
        </p>
      </div>
    </section>
  );
}
