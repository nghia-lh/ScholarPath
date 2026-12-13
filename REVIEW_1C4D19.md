# ScholarPath – review and safe improvements (proposed 1C.4d.19)

**Base:** `ScholarPath_FULL_CODE_REVIEW.zip` uploaded by the user on 2026-12-07. This is a review candidate, **not a blanket eligibility release**. The original verified catalog, review evidence, Prolog programs and frontend are unchanged by this patch.

## Confirmed inventory

- 54 scholarships, 1 program, 53 sources in verified catalog.
- 54 review mappings, **2 directly normalized requirement claims** in `reports/requirement_reviews.json`. Some additional Fulbright conditions exist under the versioned cycle-specific detail subtree and must not be counted as generic normalized claims.
- 0 full human-release candidates based on four attestation checks and unresolved conditions.
- 1 GPA reference rule labeled `official_rule_reviewed`, for Griffith. Its calculation is a **reference**, not a universal conversion or authorized eligibility override.
- Validator: 0 errors, 56 warnings (mostly closed automation). This is expected until actual complete evidence is reviewed.
- User environment previously reported 390/390 passing. On this review environment, SWI-Prolog (`swipl`) is missing. One existing test expects HTTP 200 but receives HTTP 503 because Prolog is unavailable; it cannot be used to judge user-machine correctness.

## Actual code changes in this candidate

1. `backend/app/requirement_normalizer.py`: preserve reviewed rule metadata instead of dropping the degree, subject, credit-system, test-date-window and calculation-method qualifiers on normalization. Still rejects unverified claims and never releases eligibility.
2. `backend/app/academic_background.py`: add `subject_gpa` as a *source-scoped*, **credit-weighted** GPA resolver. Uses complete transcript, exact subject code, exact credit system and GPA scale, completed courses, unique course IDs, valid grades and positive credits; missing/ambiguous/incomparable inputs return `None` (unknown). Requires an explicit, verified-rule `calculation_method="credit_weighted_mean"`. No generic 10-point to 4-point, 7-point to 4-point, or grade-equivalence conversion.
3. `backend/app/profile_evaluator.py`: allow and validate the new field. No Python eligibility comparisons added; only SWI-Prolog can compare resolved GPA against a threshold.
4. `backend/tests/test_subject_gpa_review_hardening.py`: synthetic-only tests for weighted arithmetic, unknown, metadata preservation and Prolog integration when available.
5. `scripts/audit_eligibility_readiness.py`: read-only per-scholarship review inventory; no KB modification. Run `python3 scripts/audit_eligibility_readiness.py > eligibility_readiness.json`.

## Critical unresolved issues (do not auto-release)

**P0 – Evidence completeness.** The 54 opportunities are real catalog entries, but review count != verified rule coverage. Normalize and human-review all mandatory conditions, exceptions and program/cycle variations. Keep closed gate until a complete review is signed off.

**P0 – Fulbright field exclusions.** The cycle 2027–2028 Vietnamese official announcement says *y dược, nha khoa và y tá* are excluded. Existing Fulbright review/partial preview enumerates only `medicine`, `dentistry`, `nursing` (and does not explicitly enumerate `pharmacy`). A reviewer should reconcile the exact official scope, update the cycle-specific reviewed claim and field taxonomy, and add negative tests before making the preview authoritative. **This patch does not silently change source claims or release flags.** Official reference: https://www.moj.gov.vn/qt/thongbao/Lists/ThongBao/Attachments/3066/H%E1%BB%8Dc%20b%E1%BB%95ng%20Fulbright%202026-F.pdf

**P0 – Programme vs scholarship.** One program in the verified catalog means the system cannot yet demonstrate broad admission/eligibility/funding compatibility. Separate admission requirements from award requirements and document readiness; do not use one scholarship-wide requirement set for every university/major.

**P0 – Strict eligibility semantics.** Treat `unknown`, `violated`, `satisfied`, and `not_applicable` distinctly at the *leaf*, branch and target levels. Strong profile attributes cannot compensate for an unmet mandatory requirement. Evidence Gate is a release decision, not an eligibility decision.

**P1 – Grade equivalence.** Map official grade schemes by award, exact academic qualification, application cycle, country/institution where applicable, target scale and source excerpt. Comparison references must not update student GPA or automatically unlock rules. GPA by academic subject is only meaningful when the official requirement states how courses and weights are defined.

**P1 – Work experience.** Current `professional_experience.py` merges overlapping professional intervals after bachelor's completion. It does not establish employer verification, full-time-equivalent conversion, paid/unpaid eligibility, sector relevance or deadline-specific exceptions. Each requires source-scoped rules and self-reported-vs-verified evidence distinction.

**P1 – Degree/field requirements.** Include relevant prerequisite credits, discipline-specific GPA, individual course thresholds, GRE/GMAT/SAT/subject tests (and score *sections*, versions and validity windows), certified language bands, nationality/residence, admitted-to-program dependencies, document counts, portfolio/writing samples and exceptions. Enforce only if the specific award or program/cycle requires them.

**P1 – Fulbright current vs historical.** Keep 2027–2028 as a distinct historical application cycle; do not merge requirements from 2028–2029 (whose announcement has now been published) into it. Application deadline/availability must be separate from historical eligibility.

**P1 – API and frontend.** Partial Prolog previews exist as dedicated modules but a complete production-safe explanation contract and frontend integration for every criterion should be verified. Clearly label staged partial results as *not* full eligibility; show missing evidence and source/cycle.

**P2 – DSS features.** The original v1.1 guide requires financial feasibility, ranking MCDA with controllable weights, what-if, independent admission/scholarship/funding reasoning, combinations, research/professor fit, source verification, applicant path planning, portfolio, Ask (NLU) and RAG. These must be implemented/tested as separate milestones, with Prolog as the single authority for eligibility and LLM/RAG restricted to query parsing and evidence retrieval. Do not assume all are complete based on filenames.

## Acceptance criteria before releasing an opportunity

1. Exact scholarship, issuer, level, eligible programs/majors, intake/cycle, nationality and applicant group are identified.
2. Each mandatory, exception, OR/AND, negative, dependent, date and supporting-document condition has an official source ID and local excerpt/locator, with reviewer sign-off and no unresolved mandatory entries.
3. Special criteria are included **only where applicable**, with exact GPA conversion policy, subject mapping, employment definition, language/test validity and major-specific requirement.
4. Complete requirement tree passes schema checks, source audit and unit/property-style tests, including missing, boundary, incompatible and negative profiles; no false eligible.
5. SWI-Prolog evaluates nested rules, generates explanation tree and reaches expected outcomes; Python/UI do not substitute an evaluator.
6. Separate admission, funding compatibility, application availability, and documentation readiness; historical cycle remains queryable.
7. Versioned release is reviewed in diff, regression suite passes, and UI displays source/version/unknown reasons. Only then enable automated eligibility for the specific approved scope.

## Prioritized development stages

- **1C.4d.19 (this patch):** metadata-preserving normalization, subject GPA foundation, automated readiness inventory.
- **1C.4d.20:** fix verified source-review gaps and Fulbright major/field taxonomy; tests for GRE/special documents/certificate validity for exact cycle.
- **1C.4d.21:** unify a typed, scope-aware requirement DSL covering programme/award/cycle, dynamic conditions and exclusions; source trace across nesting.
- **1C.4d.22:** automate release checks and freeze versioned artifacts; SWI-Prolog end-to-end eligibility tests for first 3–5 deeply reviewed cases; do not aim for 54 releases immediately.
- **1D:** fill genuine programs/linked funding; programme admission + award eligibility + financial feasibility + MCDA + what-if demo.
- **1E+:** ASK/RAG, research match, funding stacking, portfolio, planning, sensitivity, source monitoring and report. All remain subordinate to Prolog eligibility architecture.

## Local validation

```bash
python3 -m pytest backend/tests/test_subject_gpa_review_hardening.py backend/tests/test_requirement_normalizer.py backend/tests/test_academic_background.py -q
python3 scripts/audit_eligibility_readiness.py > eligibility_readiness.json
python3 -m pytest backend/tests -q
python3 -m backend.app.knowledge_base_validator
cd frontend && npm ci && npm run build && npm run lint
```

**Do not replace the live project until a Git commit or clean backup is saved.** These modified files may be reviewed individually or copied as full replacements. The patch deliberately does not mutate `data/verified/*.json`, `reports/requirement_reviews.json` or any Prolog decision code.
