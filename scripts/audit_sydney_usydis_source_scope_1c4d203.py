"""Read-only USYDIS 2027 policy scope audit; candidate is NOT released."""
import json
from backend.app.sydney_usydis_initial_scope import _candidate, _source_scope


def audit():
    candidate = _candidate()
    verified_dates = _source_scope(candidate)
    policy = candidate['source_scoped_initial_applicant_policy_draft']
    return {
        'candidate_id':candidate['id'],
        'award_variant':candidate['selected_award_variant'],
        'verified_cycle':candidate['verified_policy_cycle'],
        'source_scope_integrity':verified_dates is not None,
        'source_observation_count':len(policy['mandatory_source_observations']),
        'research_periods':list(verified_dates) if verified_dates else [],
        'prolog_operator_structure':'AND(international,HDR,OR(commencing_AND(admission_on_time,form),enrolled_AND(form)),form_on_time)',
        'missing_release_evidence':list(candidate.get('unresolved') or []),
        'full_scholarship_eligibility':'unknown',
        'status':'prolog_candidate_source_subset_NOT_released',
        'catalog_eligibility_automation_activated':False,
        'award_selection':'not_evaluated',
    }


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2, ensure_ascii=False))
