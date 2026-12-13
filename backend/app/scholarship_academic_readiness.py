"""Source-scoped academic readiness, independent of the scholarship verdict.

Compare declared certificate scores for a specifically selected reviewed course.
Reviewed timing and alternative pathways are separate partial components.
Full admission and awards are NOT inferred.
All threshold comparisons and report alternatives are evaluated by SWI-Prolog.
"""
from __future__ import annotations

from datetime import date, timedelta
from calendar import monthrange
from copy import deepcopy
from .qualification_dates import parse_iso_date, consistent_report_date
from .academic_background import resolve_completed_degree
from .profile_evaluator import numeric_score, maastricht_programme_fact, declared_target_degree
from .research_profile import publication_counts
from .verified_catalog import get_verified_sources
from .verified_tree_bridge import evaluate_verified_tree
from .fact_identity import same_json_fact

RESEARCH_AWARDS = frozenset({'griffith_guiprs', 'griffith_guprs'})
GRIFFITH_COURSEWORK = frozenset({'griffith_vice_chancellor_international', 'griffith_international_academic_merit'})
BRISTOL = 'bristol_think_big_scholarship'
DEAKIN = 'deakin_international_excellence'
MONASH = 'monash_international_merit_undergraduate'
UNSW = frozenset({'unsw_international_student_award', 'unsw_international_scientia_coursework'})
MAASTRICHT = 'maastricht_nl_high_potential_scholarship'
AWARDS = RESEARCH_AWARDS | GRIFFITH_COURSEWORK | UNSW | {BRISTOL, DEAKIN, MONASH, MAASTRICHT}
# Course identity is an explicit user choice, never guessed from degree level.
# These are limited score-policy routes, not new admission releases.
COURSES = {
    '6001': ('phd', RESEARCH_AWARDS, 'src_griffith_phd_6001_elp_20261213', 'https://www.griffith.edu.au/study/degrees/doctor-of-philosophy-6001', 'griffith'),
    '5001': ('research_master', RESEARCH_AWARDS, 'src_griffith_mphil_5001_elp_20261213', 'https://www.griffith.edu.au/study/degrees/master-of-philosophy-5001', 'griffith'),
    '1534': ('bachelor', GRIFFITH_COURSEWORK, 'src_griffith_cs_1534_elp_20261213', 'https://www.griffith.edu.au/study/degrees/bachelor-of-computer-science-1534', 'griffith'),
    '5612': ('master_coursework', GRIFFITH_COURSEWORK, 'src_griffith_mit_5612_elp_20261213', 'https://www.griffith.edu.au/study/degrees/master-of-information-technology-5612', 'griffith'),
    'bristol_cs_conversion': ('master_coursework', {BRISTOL}, 'src_bristol_profile_e_20261213', 'https://www.bristol.ac.uk/study/language-requirements/profile-e/', 'bristol'),
    'monash_c2001': ('bachelor', {MONASH}, 'src_monash_c2001_elp_20261213', 'https://www.monash.edu/study/courses/find-a-course/computer-science-c2001?international=true', 'monash'),
    'unsw_cs': ('bachelor', UNSW, 'src_unsw_ielts_20261213', 'https://www.unsw.edu.au/study/how-to-apply/english-language-requirements', 'unsw'),
    'unsw_mit': ('master_coursework', UNSW, 'src_unsw_ielts_20261213', 'https://www.unsw.edu.au/study/how-to-apply/english-language-requirements', 'unsw'),
    'deakin_cs': ('bachelor', {DEAKIN}, 'src_deakin_cs_s306_2027_20261213', 'https://www.deakin.edu.au/course/bachelor-computer-science-international', 'deakin_bachelor'),
    'deakin_mit': ('master_coursework', {DEAKIN}, 'src_deakin_mit_elp_20261213', 'https://www.deakin.edu.au/course/master-information-technology-international', 'deakin'),
}
TIPS_ID = 'src_griffith_research_selection_tips_20261213'
TIPS_URL = 'https://www.griffith.edu.au/research-study/scholarships/application-tips?v=0.5.0'
BRISTOL_COURSE_SOURCE = 'src_bristol_cs_conversion_msc_2027'
BRISTOL_COURSE_URL = 'https://www.bristol.ac.uk/study/postgraduate/taught/msc-computer-science-conversion/'
BRISTOL_VIETNAM = ('src_bristol_vietnam_postgrad_311', 'https://www.bristol.ac.uk/international/countries/vietnam.html')
UNSW_COURSE_SOURCES = {
    'unsw_cs': ('src_unsw_cs_elp_20261213', 'https://www.unsw.edu.au/study/undergraduate/bachelor-of-computer-science'),
    'unsw_mit': ('src_unsw_mit_elp_20261213', 'https://www.unsw.edu.au/study/postgraduate/master-of-information-technology'),
}
COURSE_NAMES = {
    '6001': 'Griffith Doctor of Philosophy (6001)', '5001': 'Griffith Master of Philosophy (5001)',
    '1534': 'Griffith Bachelor of Computer Science (1534)', '5612': 'Griffith Master of Information Technology (5612)',
    'bristol_cs_conversion': 'Bristol MSc Computer Science (Conversion)', 'deakin_mit': 'Deakin Master of Information Technology',
    'monash_c2001': 'Monash Bachelor of Computer Science (C2001)', 'unsw_cs': 'UNSW Sydney Bachelor of Science (Computer Science)',
    'unsw_mit': 'UNSW Sydney Master of Information Technology',
    'deakin_cs': 'Deakin Bachelor of Computer Science (S306)',
}
SECONDARY_ENTRY = {
    'monash_c2001': (2027, 'src_monash_c2001_academic_2027_306', 'https://www.monash.edu/study/courses/find-a-course/computer-science-c2001?international=true', {'vietnam':8.28,'ib':28,'sat':1190,'act':24}),
    'deakin_cs': (2027, 'src_deakin_guide_2027_306', 'https://www.deakin.edu.au/__data/assets/pdf_file/0034/274669/deakin-international-course-guide.pdf', {'vietnam':7.5,'ib':25}),
    'unsw_cs': (2027, 'src_unsw_ug_guide_2027_306', 'https://www.unsw.edu.au/content/dam/pdfs/future-students/2027-int-ug-entry-table.pdf', {'ib':34,'sat':1240,'act':26}),
    '1534': (2026, 'src_griffith_guide_2026_306', 'https://www.griffith.edu.au/__data/assets/pdf_file/0035/2193587/Griffith-University-2026-International-Study-Guide-Digital.pdf', {'vietnam':7.5,'ib':26}),
}

FIELDS = ('score', 'listening', 'reading', 'writing', 'speaking')
IELTS_SCORING_SOURCE = ('src_ielts_band_arithmetic_320', 'https://ielts.org/take-a-test/your-results/ielts-scoring-in-detail')

def _ielts_scoring_trusted(sources):
    rows = [r for r in sources if r.get('id') == IELTS_SCORING_SOURCE[0]]
    return len(rows) == 1 and rows[0].get('url') == IELTS_SCORING_SOURCE[1] and rows[0].get('status') == 'official_source_reviewed' and rows[0].get('source_type') == 'official_test_provider_website'

def ielts_overall_from_bands(bands):
    """Four half-band operands; round .25/.75 up, not Python bankers rounding."""
    if len(bands) != 4 or any(v is None for v in bands):
        return None
    return ((sum(int(v * 2) for v in bands) + 2) // 4) / 2



def _trusted(source_id, url, sources, *, allow_partial=False):
    matching = [s for s in sources if s.get('id') == source_id]
    statuses = {'official_source_reviewed', 'official_source_reviewed_partial'} if allow_partial else {'official_source_reviewed'}
    from urllib.parse import urlsplit
    host = urlsplit(url).hostname or ''
    country = ('Australia' if host.endswith('.edu.au') or host in ('monash.edu', 'www.monash.edu') else 'United Kingdom' if host.endswith('.ac.uk')
               else 'Netherlands' if host.endswith('.maastrichtuniversity.nl') else None)
    return (len(matching) == 1 and matching[0].get('url') == url
            and matching[0].get('source_type') == 'official_university_website'
            and matching[0].get('status') in statuses
            and (country is None or matching[0].get('country') == country))


def _osr_trusted(sources):
    rows = [r for r in sources if r.get('id') == OSR_SOURCE[0]]
    return len(rows) == 1 and rows[0].get('url') == OSR_SOURCE[1] and rows[0].get('status') == 'official_source_reviewed' and rows[0].get('source_type') == 'official_test_provider_website'


def _score(value, maximum, *, step=1, minimum=0):
    n = numeric_score(value)
    # Validate score scale only. Prolog evaluates the actual threshold.
    return n if n is not None and minimum <= n <= maximum and (n / step).is_integer() else None


def _report_policy(cert, family):
    """Return documented threshold operands for ONE report, not a verdict."""
    kind = cert.get('certificate')
    if not isinstance(kind, str):
        return None
    if kind == 'IELTS Academic' or (kind == 'IELTS Academic One Skill Retake' and family in {'bristol', 'monash', 'unsw'}):
        return 'IELTS Academic', ((6,)*5 if family == 'deakin_bachelor' else (6.5, 6, 6, 6, 6)), (9,) * 5, .5, 0
    if kind in {'Cambridge C1 Advanced', 'Cambridge C2 Proficiency'} and family in {'deakin', 'deakin_bachelor', 'unsw', 'griffith', 'monash'}:
        thresholds = (169,)*5 if family == 'deakin_bachelor' else (180,)*5 if family == 'unsw' and kind == 'Cambridge C2 Proficiency' else (176,169,169,169,169)
        return kind, thresholds, (210 if kind == 'Cambridge C1 Advanced' else 230,)*5, 1, 80
    if kind == 'PTE Academic' and family == 'griffith':
        tested = consistent_report_date(cert)
        if not tested:
            return None
        thresholds = (55,47,47,47,47) if tested >= date(2025,8,7) else (58,50,50,50,50)
        return kind, thresholds, (90,)*5, 1, 10
    if kind == 'PTE Academic' and family in {'monash', 'bristol', 'unsw', 'deakin', 'deakin_bachelor'}:
        thresholds = {'monash': (58, 50, 50, 50, 50), 'bristol': (67, 64, 64, 64, 64),
                      'unsw': (64, 54, 54, 54, 54), 'deakin_bachelor': (52,)*5, 'deakin': (60, 52, 52, 52, 52)}[family]
        return 'PTE Academic', thresholds, (90,) * 5, 1, 10
    if kind == 'TOEFL iBT':
        variant = cert.get('toefl_variant')
        if variant not in (None, '', 'global', 'australia_120'):
            return None
        raw_date = cert.get('test_date')
        if raw_date not in (None, ''):
            tested = consistent_report_date(cert)
            if tested is None:
                return None
        # This distinct 0–120 variant is reviewed for UNSW only. Never
        # interpret it as a global 1–6 report after the scale transition.
        if variant == 'australia_120' and family != 'unsw':
            return None
    if family == 'unsw' and kind == 'TOEFL iBT':
        if cert.get('toefl_variant') != 'australia_120':
            return None
        return 'TOEFL for Australia (0–120)', (90,22,22,23,22), (120,30,30,30,30), 1, 0
    if kind != 'TOEFL iBT' or family not in {'griffith', 'bristol', 'monash', 'deakin', 'deakin_bachelor'}:
        return None
    # The two TOEFL scales are not interchangeable. Exact date selects policy;
    # never infer a conversion from the magnitude of the entered score.
    tested = consistent_report_date(cert)
    if tested is None:
        return None
    if family == 'deakin_bachelor':
        if tested >= date(2026, 1, 21):
            return 'TOEFL iBT (1–6)', (4,4,4,4.5,4), (6,)*5, .5, 1
        return 'TOEFL iBT (0–120)', (69,17,17,21,18), (120,30,30,30,30), 1, 0
    if family == 'deakin':
        if tested >= date(2026, 1, 21):
            return 'TOEFL iBT (1–6)', (4.5,) * 5, (6,) * 5, .5, 1
        return 'TOEFL iBT (0–120)', (79, 18, 18, 21, 18), (120, 30, 30, 30, 30), 1, 0
    if family == 'monash':
        if tested >= date(2026, 1, 21):
            return 'TOEFL iBT (1–6)', (4, 3, 3.5, 4.5, 3.5), (6,) * 5, .5, 1
        return 'TOEFL iBT (0–120)', (79, 12, 13, 21, 18), (120, 30, 30, 30, 30), 1, 0
    if tested >= date(2026, 1, 21):
        return 'TOEFL iBT (1–6)', ((4, 4, 4, 4, 3.5) if family == 'griffith' else (4.5,) * 5), (6,) * 5, .5, 1
    return 'TOEFL iBT (0–120)', ((79, 19, 19, 19, 19) if family == 'griffith' else (88, 19, 20, 22, 22)), (120, 30, 30, 30, 30), 1, 0


def evaluate_academic_readiness(scholarship_id: str, profile: dict, course_code: str | None = None, context: dict | None = None) -> dict:
    if scholarship_id not in AWARDS or not isinstance(profile, dict):
        raise ValueError('No reviewed programme-score route for this award')
    if course_code is not None and not (course_code == 'maastricht_hdt' and scholarship_id == MAASTRICHT) and (course_code not in COURSES or scholarship_id not in COURSES[course_code][1]):
        raise ValueError('Course is outside the reviewed award scope')
    if context is not None and not isinstance(context, dict):
        raise ValueError('Invalid programme assessment context')
    # An omitted context uses the same exact-course snapshot as What-if.
    # An explicit context (even empty) is the caller's current input; do not
    # merge it with older saved values or borrow from other courses.
    if context is None and course_code is not None:
        stored = profile.get('programme_contexts')
        candidate = stored.get(course_code) if isinstance(stored, dict) else None
        context = candidate if isinstance(candidate, dict) else None
    sources = get_verified_sources()
    routes = released_programme_routes(sources)
    target_degree = declared_target_degree(profile)
    is_research = scholarship_id in RESEARCH_AWARDS
    reviewed = is_research and _trusted(TIPS_ID, TIPS_URL, sources)
    result = {
        'available_courses': [{'code': r['code'], 'name': r['name'], 'secondary_entry': r.get('secondary_entry')} for r in routes if scholarship_id in r['scholarship_ids'] and (r['score_route'] or (r['code']=='maastricht_hdt' and maastricht_programme_fact(profile, allow_legacy_readiness=True)=='MSc Health and Digital Transformation')) and declared_target_degree(profile) == r['degree']],
        'scholarship_id': scholarship_id,
        'requested_programme_code': course_code,
        'programme_route_status': 'not_selected',
        'programme_assessment_scope': 'reviewed_components_only',
        'scope': 'separate_programme_language_score_component',
        'research_counts': publication_counts(profile) if is_research else None,
        'research_selection_source_url': TIPS_URL if reviewed else None,
        'english_evidence_required_at_application': True if reviewed else None,
        'english_evidence_readiness': 'unknown',
        'assessment_basis': 'student_declared_facts',
        'applicant_document_verification_required': False,
        'application_documents_scope': 'external_application_guidance_only',
        'overall_admission_eligibility': 'unknown',
        'scholarship_verdict_changed': False,
        'language_score_component': {'status': 'unknown', 'reasoning_engine': 'not_evaluated', 'conditions': []},
    }
    # Evidence/route applicability is not an eligibility verdict. Reject a
    # stale selection before evaluating any unrelated academic components.
    if course_code is not None:
        expected_degree = 'master_coursework' if course_code == 'maastricht_hdt' else COURSES[course_code][0]
        if target_degree != expected_degree:
            result['programme_route_status'] = 'degree_missing_or_outside_route'
        elif not any(r['code'] == course_code and scholarship_id in r['scholarship_ids'] for r in routes):
            result['programme_route_status'] = 'route_evidence_unavailable'
        elif course_code == 'maastricht_hdt' and maastricht_programme_fact(profile, allow_legacy_readiness=True) != 'MSc Health and Digital Transformation':
            result['programme_route_status'] = 'programme_identity_unresolved'
        elif course_code == 'maastricht_hdt' and not _trusted(*MAASTRICHT_GRE, sources):
            result['programme_route_status'] = 'route_evidence_unavailable'
        else:
            result['programme_route_status'] = 'reviewed_route'
        if result['programme_route_status'] != 'reviewed_route':
            result['programme_next_steps'] = readiness_steps(result)
            result['programme_entry_review'] = programme_entry_review(result)
            return result
    if scholarship_id == MAASTRICHT and _trusted(MAASTRICHT_SOURCE, MAASTRICHT_URL, sources):
        result['programme_guidance'] = {'name': 'Maastricht MSc Health and Digital Transformation (example participating programme)', 'url': MAASTRICHT_URL,
            'cycle': '2027–2028 (September 2027)',
            'notes': ['This programme is on the published scholarship programme list; MSc Artificial Intelligence is not.',
                      'For this programme, the language questionnaire determines which evidence is required. No numeric cutoff is inferred.',
                      'A relevant Dutch university bachelor awarded before September 2027 has a direct published route; other EEA or bachelor-plus-master cases are reviewed by the Board.',
                      'A relevant non-EEA university bachelor route requires a sufficient GRE General report; a professional bachelor route can demonstrate academic skills by a thesis and at least 12 relevant additional ECTS in statistics and methodology, or GRE. The admissions board determines relevance.',
                      'Scholarship applicants must respect the programme scholarship application deadline of 10 December 2026; application status is separate from eligibility.']}
    if (scholarship_id == MAASTRICHT and declared_target_degree(profile) == 'master_coursework'
            and maastricht_programme_fact(profile, allow_legacy_readiness=True) == 'MSc Health and Digital Transformation'
            and any(r['code']=='maastricht_hdt' for r in routes)
            and _trusted(MAASTRICHT_SOURCE, MAASTRICHT_URL, sources) and _trusted(*MAASTRICHT_GRE, sources)):
        result['maastricht_gre_score_component'] = _gre_component(profile)
        result['maastricht_gre_source_url'] = MAASTRICHT_GRE[1]
        result['academic_entry_component'] = _maastricht_academic_skills(profile)
        result['academic_entry_source_url'] = MAASTRICHT_URL
        result['maastricht_academic_scope'] = 'Dutch university bachelor: listed relevant domain and award date; professional bachelor: thesis plus relevant extra ECTS OR sufficient GRE; non-EEA university bachelor: GRE; other routes require Board review. Only one declared completed bachelor record is used.'
    if reviewed and target_degree in ('research_master', 'phd'):
        from .research_profile import research_inventory
        result['research_inventory'] = research_inventory(profile)
        if scholarship_id in RESEARCH_AWARDS and isinstance(profile.get('academic_history'), list) and profile['academic_history'] and _trusted(*GRIFFITH_EQUIVALENCE, sources):
            result['research_equivalence_source_url'] = GRIFFITH_EQUIVALENCE[1]
            result['research_standard_pathways'] = _griffith_standard_research_paths(profile, first_class=scholarship_id=='griffith_guprs')
            result['research_qualification_component'] = _research_qualification_component(profile, first_class=scholarship_id=='griffith_guprs')
            result['research_qualification_label'] = 'Class I' if scholarship_id=='griffith_guprs' else 'Class IIA'
        result['research_selection_factors'] = ['Grades in the research-focused qualification, GPA and thesis grades',
            'Standing of the institution where substantial research training was completed',
            'Research outputs and opportunity to publish; no universal minimum publication count']
    if course_code is None or course_code == 'maastricht_hdt':
        if course_code == 'maastricht_hdt' and 'maastricht_gre_score_component' in result:
            result['programme_code'] = course_code
            result['programme_source_url'] = MAASTRICHT_URL
        elif 'academic_entry_component' in result or 'research_standard_pathways' in result:
            result['programme_route_status'] = 'profile_linked_components'
        result['programme_next_steps'] = readiness_steps(result)
        result['programme_entry_review'] = programme_entry_review(result)
        return result
    if not any(r['code']==course_code and scholarship_id in r['scholarship_ids'] for r in routes):
        return result
    degree, _, source_id, url, family = COURSES[course_code]
    if declared_target_degree(profile) != degree:
        return result
    if not _trusted(source_id, url, sources):
        return result
    source_ids = {source_id}
    if family == 'bristol':
        if not _trusted(BRISTOL_COURSE_SOURCE, BRISTOL_COURSE_URL, sources, allow_partial=True):
            return result
        source_ids.add(BRISTOL_COURSE_SOURCE)
        result['programme_source_url'] = BRISTOL_COURSE_URL
        result['language_policy_source_url'] = url
    elif family == 'unsw':
        course_sid, course_url = UNSW_COURSE_SOURCES[course_code]
        if not _trusted(course_sid, course_url, sources):
            return result
        source_ids.add(course_sid)
        result['programme_source_url'] = course_url
        result['language_policy_source_url'] = url
    else:
        result['programme_source_url'] = url
    result['programme_code'] = course_code
    # Reference thresholds are exposed even without a declared report. They
    # are not applicant facts, not a synthetic certificate, and not a verdict.
    ielts_policy = _report_policy({'certificate': 'IELTS Academic'}, family)
    if ielts_policy is not None:
        result['ielts_academic_reference'] = {
            'thresholds': dict(zip(FIELDS, ielts_policy[1])),
            'source_ids': sorted(source_ids),
            'scope': 'reference_only_not_a_declared_certificate',
        }
    records = profile.get('language_certificates')
    records = records if isinstance(records, list) else []
    extra_policy = EXTRA_SCORE_SOURCES.get(family)
    extra_trusted = extra_policy is not None and _trusted(*extra_policy, sources)
    comparable = [(i, c, _report_policy(c, family)) for i, c in enumerate(records, 1) if isinstance(c, dict)]
    rules, facts = [], {}
    base_report_sources = set(source_ids)
    for index, cert, policy in comparable:
        if policy is None:
            continue
        report_sources = set(base_report_sources)
        # The new PTE/TOEFL routes are only enabled with their specific policy source.
        if (family in {'deakin', 'deakin_bachelor'} and cert.get('certificate') in {'PTE Academic', 'TOEFL iBT', 'Cambridge C1 Advanced', 'Cambridge C2 Proficiency'}) or (family in {'bristol', 'unsw'} and cert.get('certificate') in {'PTE Academic','Cambridge C1 Advanced','Cambridge C2 Proficiency'}):
            if not extra_trusted:
                continue
            report_sources.add(extra_policy[0])
        if cert.get('certificate') == 'IELTS Academic One Skill Retake':
            if not _osr_trusted(sources):
                continue
            report_sources.add(OSR_SOURCE[0])
        label, thresholds, maxima, step, minimum = policy
        children = []
        # Validate declared operands, not eligibility. A complete 0–120 TOEFL
        # total is the sum of the four section scores. Conflicting facts are
        # not a failed qualification and must not produce a positive verdict.
        scores = [_score(cert.get(field), maximum, step=step, minimum=minimum) for field, maximum in zip(FIELDS, maxima)]
        if cert.get('certificate') == 'TOEFL iBT' and maxima[0] == 120:
            bands = scores[1:]
            low = sum(v for v in bands if v is not None)
            high = low + 30 * bands.count(None)
            if cert.get('score') in (None, '') and low == high:
                scores[0] = low
                result.setdefault('derived_language_facts', []).append({'report_index': index, 'field': 'score', 'value': low, 'basis': 'TOEFL_120_same_report_section_sum'})
            elif cert.get('score') not in (None, '') and (scores[0] is not None and not low <= scores[0] <= high or low == high and scores[0] != low):
                # Bounds establish arithmetic consistency, not admission. Even
                # a partial report can contradict its declared total.
                scores = [None] * len(FIELDS)
                result.setdefault('language_report_conflicts', []).append({'report_index': index, 'reason': 'TOEFL_120_total_section_mismatch'})
        # IELTS Academic overall is a deterministic score normalization, not
        # an admission rule. OSR uses the updated report's four section bands.
        if cert.get('certificate') in ('IELTS Academic', 'IELTS Academic One Skill Retake') and _ielts_scoring_trusted(sources):
            bands = scores[1:]
            total = ielts_overall_from_bands(bands)
            low = ielts_overall_from_bands([0 if v is None else v for v in bands])
            high = ielts_overall_from_bands([9 if v is None else v for v in bands])
            if total is not None:
                report_sources.add(IELTS_SCORING_SOURCE[0])
            if total is not None and cert.get('score') in (None, ''):
                scores[0] = total
                result.setdefault('derived_language_facts', []).append({'report_index': index, 'field': 'score', 'value': total, 'basis': 'IELTS_same_report_rounded_mean', 'source_url': IELTS_SCORING_SOURCE[1]})
            elif cert.get('score') not in (None, '') and (scores[0] is not None and not low <= scores[0] <= high or total is not None and scores[0] != total):
                report_sources.add(IELTS_SCORING_SOURCE[0])
                scores = [None] * len(FIELDS)
                result.setdefault('language_report_conflicts', []).append({'report_index': index, 'reason': 'IELTS_overall_band_mismatch', 'source_url': IELTS_SCORING_SOURCE[1]})
        for field, threshold, actual in zip(FIELDS, thresholds, scores):
            name = f'language_report_{index}_{field}'
            facts[name] = actual
            children.append({'field': name, 'certificate': f'{label} · report {index} · {"overall" if field == "score" else field}', 'operator': 'minimum', 'expected': threshold,
                             'verified': True, 'evidence_reviewed': True,
                             'source_ids': sorted(report_sources), 'evidence_excerpt': f'{label}: minimum {threshold} for {field} in this programme'})
        source_ids.update(report_sources)
        rules.append({'operator': 'all', 'rules': children})
    if not rules:
        # No supported, date-comparable report: explicitly pass an unknown
        # score to Prolog, rather than treating missing IELTS as failed English.
        field = 'language_comparable_report'
        rules = [{'field': field, 'operator': 'equals', 'expected': True, 'verified': True,
                  'evidence_reviewed': True, 'source_ids': sorted(source_ids)}]
        facts[field] = None
    out = evaluate_verified_tree([{'operator': 'any', 'rules': rules}], facts,
                                 lambda p, r: p.get(r['field']), source_ids)
    result['language_score_component'] = out
    # A selected route must evaluate profile-derived components even without a panel context.
    from .academic_background import reuse_degree_context
    context, conflicts = reuse_degree_context(profile, course_code, context or {})
    result['profile_context_conflicts'] = conflicts
    # A single explicitly declared qualification can supply the score basis;
    # it does not establish admission, select a programme, or invent a date.
    if course_code in SECONDARY_ENTRY:
        year, sid, url, routes = SECONDARY_ENTRY[course_code]
        if _trusted(sid, url, sources) and context.get('secondary_entry_route') in (None, ''):
            route = declared_secondary_route(profile, routes)
            if route is not None:
                context['secondary_entry_route'] = route
                result['derived_secondary_entry_route'] = route
    result.update(_extended_components(course_code, profile, context, rules, facts, source_ids, sources))
    # Expose only a source-gated, reviewed route; do not promote partial results.
    result['programme_assessment_scope'] = 'reviewed_components_only'
    result['programme_next_steps'] = readiness_steps(result)
    result['programme_entry_review'] = programme_entry_review(result)
    return result


def programme_entry_review(result):
    """Summarize partial SWI-Prolog components for cross-view consistency.

    A failed reviewed route is not proof that full admission is impossible.
    This metadata must never replace a scholarship rule or applicant claim.
    """
    # Prefer the enclosing Prolog OR/pathway result. Do not report a
    # failed alternative as a mandatory shortfall, and do not drop a
    # reviewed score/grade simply because its enclosing route is absent.
    def executed(key):
        row = result.get(key)
        return (isinstance(row, dict) and row.get('reasoning_engine') == 'swi_prolog'
                and row.get('status') in ('satisfied', 'violated', 'unknown'))

    keys = ['academic_entry_component', 'academic_entry_grade_component',
            'subject_prerequisite_component']
    for alternatives in (('reviewed_english_pathways', 'standard_dated_score_component', 'language_score_component'),
                         ('research_standard_pathways', 'research_qualification_component')):
        selected = next((key for key in alternatives if executed(key)), None)
        if selected is not None:
            keys.append(selected)
    components = {key: result[key]['status'] for key in keys if executed(key)}
    return {'scope': 'reviewed_components_only', 'route_status': result.get('programme_route_status', 'not_selected'),
            'component_statuses': components,
            'unmet_components': [k for k, status in components.items() if status == 'violated'],
            'unknown_components': [k for k, status in components.items() if status == 'unknown'],
            'full_admission_status': 'unknown'}


# Source-scoped standard test timing. Griffith coursework lists a two-year age
# limit but the precise anchor is not established here; do not guess it.
GRIFFITH_MIT_DEGREE = ('src_griffith_mit_degree_307', 'https://www.griffith.edu.au/study/degrees/master-of-information-technology-5612?location=intl&pathway=nsl')
UNSW_MIT_ACADEMIC = ('src_unsw_mit_entry_20261213', 'https://www.unsw.edu.au/study/postgraduate/master-of-information-technology')
GRIFFITH_EQUIVALENCE = ('src_griffith_hdr_equivalence_20261213', 'https://www.griffith.edu.au/research-study/equivalent-qualifications')
MAASTRICHT_SOURCE = 'src_maastricht_hdt_admissions_20261213'
MAASTRICHT_URL = 'https://www.maastrichtuniversity.nl/education/master/programmes/health-and-digital-transformation/admission-requirements'
MAASTRICHT_GRE = ('src_maastricht_fhml_gre_20261213', 'https://www.maastrichtuniversity.nl/additional-requirement-masters-fhml-gre-test')
MONASH_TIMING = ('src_monash_elp_general_20261213', 'https://www.monash.edu/admissions/entry-requirements/english-language')
DEAKIN_TIMING = ('src_deakin_elp_general_20261213', 'https://www.deakin.edu.au/study/how-to-apply/english-language-requirements')
OSR_SOURCE = ('src_ielts_osr_report_20261212', 'https://ielts.org/organisations/ielts-for-organisations/verifying-ielts-results/one-skill-retake')
BRISTOL_POLICY = ('src_bristol_profile_e_20261213', 'https://www.bristol.ac.uk/study/language-requirements/profile-e/')
UNSW_POLICY = ('src_unsw_ielts_20261213', 'https://www.unsw.edu.au/study/how-to-apply/english-language-requirements')
EXTRA_SCORE_SOURCES = {'deakin': DEAKIN_TIMING, 'deakin_bachelor': DEAKIN_TIMING, 'bristol': BRISTOL_POLICY, 'unsw': UNSW_POLICY}
TIMING = {'monash_c2001': MONASH_TIMING, 'unsw_cs': UNSW_POLICY, 'unsw_mit': UNSW_POLICY,
          'bristol_cs_conversion': BRISTOL_POLICY, 'deakin_mit': DEAKIN_TIMING, 'deakin_cs': DEAKIN_TIMING,
          '5001': (COURSES['5001'][2], COURSES['5001'][3])}
# Deakin's published list, not inferred from nationality or location.
DEAKIN_ENGLISH_COUNTRIES = ['Antigua and Barbuda','Australia','Bahamas','Barbados','Belize','Botswana','Canada','Fiji','Gambia','Guyana','Ireland','Jamaica','Kenya','Kiribati','Lesotho','Liberia','Malawi','Mauritius','New Zealand','Nigeria','Papua New Guinea','Samoa','Sierra Leone','Singapore','Solomon Islands','South Africa','St Kitts and Nevis','St Lucia','Tanzania','Tonga','Trinidad and Tobago','Uganda','United Kingdom','United States of America','Zambia','Zimbabwe']


def _leaf(field, expected, source, label, operator='equals'):
    return {'field': field, 'operator': operator, 'expected': expected, 'certificate': label,
            'verified': True, 'evidence_reviewed': True, 'source_ids': [source]}


def _gre_operands(profile):
    """GRE score-only check for a specifically selected participating course.
    Whether GRE is required, report validity and Board decisions remain separate.
    No scores are combined between reports or inferred from a total.
    """
    source = MAASTRICHT_GRE[0]
    sources = {source, MAASTRICHT_SOURCE}
    records = profile.get('academic_tests')
    records = records if isinstance(records, list) else []
    branches, facts = [], {}
    for index, record in enumerate(records, 1):
        if not isinstance(record, dict) or record.get('exam') != 'GRE General':
            continue
        leaves = []
        for key, minimum, low, high, step in [('verbal',144,130,170,1),('quantitative',144,130,170,1),('analytical_writing',3.0,0,6,.5)]:
            field = f'gre_report_{index}_{key}'
            facts[field] = _score(record.get(key), high, step=step, minimum=low)
            leaves.append(_leaf(field, minimum, source, f'GRE General report {index}: {key}', 'minimum'))
        branches.append({'operator':'all','rules':leaves})
    if not branches:
        branches.append(_leaf('gre_general_report', True, source, 'Comparable GRE General report required'))
    return {'operator':'any','rules':branches}, facts, sources


def _gre_component(profile):
    tree, facts, sources = _gre_operands(profile)
    return evaluate_verified_tree([tree], facts, lambda p,r:p.get(r['field']), sources)


# Maastricht explicitly includes Switzerland and the UK in the EEA route.
_MAASTRICHT_EEA = frozenset('Austria|Belgium|Bulgaria|Croatia|Cyprus|Czech Republic|Czechia|Denmark|Estonia|Finland|France|Germany|Greece|Hungary|Iceland|Ireland|Italy|Latvia|Liechtenstein|Lithuania|Luxembourg|Malta|Netherlands|Norway|Poland|Portugal|Romania|Slovakia|Slovenia|Spain|Sweden|Switzerland|United Kingdom'.casefold().split('|'))

def _single_completed_bachelor(profile):
    history = profile.get('academic_history')
    rows = [r for r in history if isinstance(r,dict) and r.get('degree_level')=='bachelor' and r.get('status')=='completed'] if isinstance(history,list) else []
    return rows[0] if len(rows)==1 else {}

def _declared_bool(value):
    return value if type(value) is bool else {'yes':True,'no':False}.get(value) if isinstance(value,str) else None

# Exact listed fields only; other domains may still be relevant after Board review.
_MAASTRICHT_DUTCH_FIELDS = frozenset(x.casefold() for x in (
    'Biology','Biomedical Sciences','Biomedical Technology','Brain Science',
    'Business Administration','Business Economics','Economics','Business and Management',
    'Data Science','Dentistry','European Public Health','European Studies','Health and Life',
    'Health and Society','Health Economics','Health Sciences','Medical Informatics',
    'Informatics','International Business Studies','Life Sciences','Medicine',
    'Movement Sciences','Neurosciences','Nutrition and Health','Pharmacy','Psychology',
    'Regenerative Medicine and Technology','Sociology'))


def _bristol_standard_degree_grade(profile):
    """Native UK classification only; below-standard is a review, not rejection."""
    sid = BRISTOL_COURSE_SOURCE
    r = _single_completed_bachelor(profile)
    country = str(r.get('award_country') or '').strip().casefold()
    raw = str(r.get('honours_classification') or '').strip().casefold()
    classes = {'first class':'first','first class honours':'first','first-class honours':'first','1st':'first',
               'upper second class':'2:1','upper second-class honours':'2:1','upper second class honours':'2:1','2:1':'2:1',
               'lower second class':'2:2','lower second-class honours':'2:2','lower second class honours':'2:2','2:2':'2:2',
               'third class':'third','third class honours':'third','third-class honours':'third','3rd':'third'}
    grade = classes.get(raw) if country in ('united kingdom','uk','england','scotland','wales','northern ireland') else None
    return evaluate_verified_tree([_leaf('bristol_standard_uk_class',['first','2:1'],sid,'Typical UK honours classification (2:1 or first; foreign equivalents and lower-grade discretion are separate)','one_of')],
        {'bristol_standard_uk_class':grade},lambda p,r:p.get(r['field']),{sid})


def _maastricht_academic_skills(profile):
    """Review the academic-skills component only, never Board relevance or admission."""
    gre, facts, sources = _gre_operands(profile)
    r = _single_completed_bachelor(profile)
    sid = MAASTRICHT_SOURCE
    route = r.get('maastricht_education_route')
    country = str(r.get('award_country') or '').strip().casefold()
    # A completed master's may create a different Board-reviewed route. Do not
    # make a GRE requirement unconditional in this case.
    history = profile.get('academic_history')
    has_master = any(isinstance(d,dict) and d.get('degree_level') in ('master','research_master') and d.get('status')=='completed' for d in history) if isinstance(history,list) else False
    day = parse_iso_date(r.get('completion_date'))
    if has_master or not day or not country or (route=='non_eea_university' and country in _MAASTRICHT_EEA) or (route=='eea_university' and country not in _MAASTRICHT_EEA):
        route = None
    if route == 'dutch_university' and country != 'netherlands':
        route = None
    if route not in ('professional_bachelor','non_eea_university','eea_university','dutch_university'):
        route = None
    facts.update({'hdt_route':route,'hdt_bachelor_award_date':_date_number(day),
                  'hdt_thesis_completed':_declared_bool(r.get('thesis_completed')),
                  'hdt_relevant_additional_ects':None})
    credits = numeric_score(r.get('maastricht_relevant_additional_ects'))
    if credits is not None and credits >= 0:
        facts['hdt_relevant_additional_ects'] = credits
    professional = {'operator':'all','rules':[_leaf('hdt_route','professional_bachelor',sid,'Declared professional bachelor route'),
        {'operator':'any','rules':[{'operator':'all','rules':[_leaf('hdt_thesis_completed',True,sid,'Completed thesis'),_leaf('hdt_relevant_additional_ects',12,sid,'Additional relevant statistics and methodology ECTS (Board relevance remains unconfirmed)','minimum')]},deepcopy(gre)]}]}
    non_eea = {'operator':'all','rules':[_leaf('hdt_route','non_eea_university',sid,'Declared non-EEA university bachelor route'),deepcopy(gre)]}
    # An EEA or alternative degree route is not an automatic pass: the Board
    # may ask for further evidence. Keep explicit unknown branch only if relevant.
    other = {'operator':'all','rules':[_leaf('hdt_route','eea_university',sid,'EEA university route'),_leaf('hdt_board_review',True,sid,'Board assessment of academic skills')]}
    if route is None:
        return evaluate_verified_tree([_leaf('hdt_route_resolved',True,sid,'Unambiguous completed bachelor and education route required; Board reviews other routes')],{},lambda p,r:p.get(r['field']),sources)
    if route == 'dutch_university':
        # No GRE is imposed for this published direct route. Unlisted fields
        # remain unknown, as the list is expressly non-exhaustive.
        field = str(r.get('field_of_study') or '').strip().casefold()
        facts['hdt_dutch_listed_field'] = field if field in _MAASTRICHT_DUTCH_FIELDS else None
        tree = [_leaf('hdt_bachelor_award_date',20270831,sid,'Bachelor awarded before 1 September 2027','maximum'),
                _leaf('hdt_dutch_listed_field',sorted(_MAASTRICHT_DUTCH_FIELDS),sid,'Declared Dutch university bachelor in a listed relevant domain','one_of')]
    else:
        tree = [_leaf('hdt_bachelor_award_date',20270831,sid,'Bachelor awarded before 1 September 2027','maximum'),{'operator':'any','rules':[professional,non_eea,other]}]
    return evaluate_verified_tree(tree,facts,lambda p,r:p.get(r['field']),sources)


def _empty_component():
    return {'status': 'unknown', 'reasoning_engine': 'not_evaluated', 'conditions': []}


def _date_number(day):
    return day.year * 10000 + day.month * 100 + day.day if day else None


def _years_before(day, years):
    year = day.year - years
    if year < 1:
        return None
    return day.replace(year=year, day=min(day.day, monthrange(year, day.month)[1]))


def _standard_window(code, context):
    start = parse_iso_date(context.get('commencement_date'))
    if start is None or start.year < 1900:
        return None, None
    if code in {'unsw_cs', 'unsw_mit'}:
        if start.year >= 2028: # published Flex-Semester change; old terms not portable
            return None, None
        term = context.get('unsw_term')
        month = {'1': 1, '2': 5, '3': 8}.get(term) if isinstance(term, str) else None
        if month is None or start.month < month or (term == '1' and start.month >= 5) or (term == '2' and start.month >= 8):
            return None, None
        return date(start.year-2, month, 1), start
    if code == 'bristol_cs_conversion':
        # This particular reviewed course has September 2027 entry.
        if (start.year, start.month) != (2027, 9):
            return None, None
        return date(2025, 9, 1), start
    return _years_before(start, 3 if code == 'monash_c2001' else 2), start


def _extended_components(code, profile, context, rules, facts, source_ids, sources):
    """Build separate evidence-backed components, never an admission verdict.

    Calendar calculations produce comparison operands; only Prolog evaluates
    minima/maxima and OR/AND. Context applies to this selected course only.
    """
    result = {'standard_dated_score_component': _empty_component(), 'alternative_english_component': _empty_component(),
              'reviewed_english_pathways': _empty_component(), 'academic_entry_component': _empty_component(),
              'standard_window': None, 'alternative_english_source_url': None,
              'academic_entry_source_url': None}
    source_ids = set(source_ids)
    policy = TIMING.get(code)
    combined = []
    inputs = deepcopy(facts)
    if policy and _trusted(*policy, sources):
        sid, url = policy
        source_ids.add(sid)
        start_min, start_max = _standard_window(code, context)
        result['standard_window'] = {'earliest_test_date': start_min.isoformat() if start_min else None,
             'latest_test_date': start_max.isoformat() if start_max else None, 'source_url': url,
             'scope': 'reviewed test scores and dates; selected test-format and One Skill Retake checks where sourced; other exceptions not decided'}
        records = profile.get('language_certificates')
        records = records if isinstance(records, list) else []
        # Preserve same-report integrity. Do not infer original dates for OSR,
        # TOEFL variant, test mode or test centre from a score alone.
        for branch in rules:
            children = branch.get('rules', [])
            if not children:
                continue
            field = children[0].get('field', '')
            try:
                index = int(field.split('_')[2])
                cert = records[index-1]
            except (ValueError, IndexError, TypeError):
                continue
            if cert.get('certificate') not in {'IELTS Academic','PTE Academic','TOEFL iBT','Cambridge C1 Advanced','Cambridge C2 Proficiency','IELTS Academic One Skill Retake'}:
                continue
            day = consistent_report_date(cert)
            name = f'language_report_{index}_date'
            inputs[name] = _date_number(day) if start_min and start_max else None
            # Without a valid anchor, expected bounds are absent: an unknown
            # explicit prerequisite rather than an invented date threshold.
            date_rules = ([_leaf(name, _date_number(start_min), sid, f'Report {index} earliest test date (YYYYMMDD)', 'minimum'),
                           _leaf(name, _date_number(start_max), sid, f'Report {index} latest test date (YYYYMMDD)', 'maximum')]
                          if start_min and start_max else [_leaf(f'{name}_anchor', True, sid, 'Exact programme commencement / term required')])
            # Format rules are specific to the accepting institution. A missing
            # declaration is UNKNOWN, never a requirement to upload proof.
            kind = cert.get('certificate')
            if (code in ('unsw_cs','unsw_mit') and kind in ('IELTS Academic','IELTS Academic One Skill Retake')) or (code == 'bristol_cs_conversion' and kind == 'PTE Academic'):
                fmt = f'language_report_{index}_official_centre'
                inputs[fmt] = {'official_centre':True,'home_or_online':False}.get(cert.get('test_centre')) if isinstance(cert.get('test_centre'),str) else None
                date_rules.append(_leaf(fmt,True,sid,'Declared test centre format (online not accepted for this route)'))
            if kind == 'IELTS Academic One Skill Retake':
                if not _osr_trusted(sources):
                    continue
                osr_sid = OSR_SOURCE[0]; source_ids.add(osr_sid)
                retake = parse_iso_date(cert.get('retake_date'))
                key = f'language_report_{index}_retake_date'
                inputs[key] = _date_number(retake)
                if day and (date.max - day).days >= 60:
                    date_rules.extend([_leaf(key,_date_number(day),osr_sid,'Retake not before original test','minimum'),
                        _leaf(key,_date_number(day+timedelta(days=60)),osr_sid,'Retake within 60 days of original test','maximum')])
                else:
                    date_rules.append(_leaf(key+'_original_known',True,osr_sid,'Original full test date required'))
                if start_max:
                    date_rules.append(_leaf(key,_date_number(start_max),sid,'Retake not after commencement','maximum'))
            combined.append({'operator':'all','rules':deepcopy(children)+date_rules})
        if not combined:
            combined = [_leaf('ordinary_comparable_report', True, sid, 'Comparable ordinary test report required')]
        result['standard_dated_score_component'] = evaluate_verified_tree([{'operator':'any','rules':combined}], inputs, lambda p,r:p.get(r['field']), source_ids)
    # An explicitly documented alternative for Deakin MIT: completed bachelor
    # from a recognised English-speaking country. Qualification facts are local
    # to the course, not nationality, and no university approval is claimed.
    alt = []
    if code == 'deakin_mit' and _trusted(*DEAKIN_TIMING, sources):
        sid = DEAKIN_TIMING[0]; source_ids.add(sid)
        course_sid = COURSES[code][2]
        inputs['deakin_bachelor_awarded'] = resolve_completed_degree(profile, {'degree_level':'bachelor'})
        # Do not pair country with an unrelated completed degree: explicit
        # confirmation that this country is for the bachelor's record selected.
        country = context.get('bachelor_award_country')
        history = profile.get('academic_history')
        bachelors = [r for r in history if isinstance(r,dict) and r.get('degree_level')=='bachelor' and r.get('status')=='completed'] if isinstance(history,list) else []
        inputs['deakin_bachelor_award_country'] = country if len(bachelors)==1 and isinstance(country,str) and country in DEAKIN_ENGLISH_COUNTRIES else ('Other country' if len(bachelors)==1 and country=='Other country' else None)
        alt = [_leaf('deakin_bachelor_awarded', True, course_sid, 'Completed bachelor degree'),
               _leaf('deakin_bachelor_award_country', DEAKIN_ENGLISH_COUNTRIES, sid, 'Country awarding this bachelor degree', 'one_of')]
        result['alternative_english_source_url'] = DEAKIN_TIMING[1]
        academic = [_leaf('deakin_bachelor_awarded', True, course_sid, '16-credit-point entry: completed bachelor degree')]
        # Explicitly only the standard bachelor route, higher qualifications and RPL not inferred.
        result['academic_entry_component'] = evaluate_verified_tree(academic, inputs, lambda p,r:p.get(r['field']), source_ids)
        result['academic_entry_source_url'] = COURSES[code][3]
    elif code == 'bristol_cs_conversion' and _trusted(*BRISTOL_POLICY, sources):
        sid = BRISTOL_POLICY[0]; source_ids.add(sid)
        start = parse_iso_date(context.get('commencement_date'))
        if start and (start.year,start.month) == (2027,9):
            # The policy counts award years, not exact anniversaries.
            raw_year = context.get('moi_award_year')
            inputs['moi_award_year'] = raw_year if type(raw_year) is int and 1900 <= raw_year <= 2100 else None
            inputs['moi_degree_kind'] = context.get('moi_degree_kind') if context.get('moi_degree_kind') in ('bachelor','master') else None
            inputs['moi_full_time_years'] = numeric_score(context.get('moi_full_time_years'))
            inputs['moi_taught_examined_english'] = context.get('moi_taught_examined_english') if type(context.get('moi_taught_examined_english')) is bool else None
            # Facts describe study, not an attestation of submitted documents.
            alt = [_leaf('moi_award_year', 2020, sid, 'Award year (2020 or later)', 'minimum'),
                   _leaf('moi_award_year', 2027, sid, 'Award year (no later than entry year)', 'maximum'),
                   _leaf('moi_taught_examined_english', True, sid, 'Fully taught and examined in English (excluding study abroad years)'),
                   {'operator':'any','rules':[{'operator':'all','rules':[_leaf('moi_degree_kind','bachelor',sid,'Bachelor qualification'),_leaf('moi_full_time_years',2,sid,'Full-time bachelor years','minimum')]},
                                             {'operator':'all','rules':[_leaf('moi_degree_kind','master',sid,'Master qualification'),_leaf('moi_full_time_years',1,sid,'Full-time master years','minimum')]}]}]
            # If the same awarded qualification has an exact date, use it
            # rather than allowing a same-year award after commencement.
            if context.get('moi_completion_date') is not None:
                inputs['moi_completion_date'] = _date_number(parse_iso_date(context['moi_completion_date']))
                alt.append(_leaf('moi_completion_date', _date_number(start), sid, 'Declared award date no later than commencement (YYYYMMDD)', 'maximum'))
            result['alternative_english_source_url'] = BRISTOL_POLICY[1]
        course_sid = BRISTOL_COURSE_SOURCE
        if _trusted(course_sid, BRISTOL_COURSE_URL, sources, allow_partial=True):
            source_ids.add(course_sid)
            inputs['bristol_prior_degree_cs_related'] = context.get('prior_degree_cs_related') if type(context.get('prior_degree_cs_related')) is bool else None
            result['academic_entry_component'] = evaluate_verified_tree([_leaf('bristol_prior_degree_cs_related',False,course_sid,'Conversion course: prior degree must not be CS or related')], inputs, lambda p,r:p.get(r['field']), source_ids)
            result['academic_entry_source_url'] = BRISTOL_COURSE_URL
            result['academic_entry_grade_component'] = _bristol_standard_degree_grade(profile)
            result['academic_entry_scope'] = 'Non-CS degree check and typical native UK honours classification. Lower grades may be considered, and international equivalence is not inferred.'
            vietnam = _single_completed_bachelor(profile)
            if str(vietnam.get('award_country') or '').strip().casefold() in ('vietnam','viet nam') and _trusted(*BRISTOL_VIETNAM, sources):
                result['country_entry_guidance'] = {'url': BRISTOL_VIETNAM[1], 'note': 'Bristol lists a Dai Hoc degree awarded from 2016 (4–6 years) and GPA 3.0 for consideration. The page does not identify the GPA scale; no numerical equivalence is inferred.'}
    if code == 'monash_c2001' and _trusted(*MONASH_TIMING, sources):
        course_sid = COURSES[code][2]; source_ids.add(course_sid)
        sid = MONASH_TIMING[0]; source_ids.add(sid)
        start = parse_iso_date(context.get('commencement_date'))
        if start and start.year == 2027:
            alt, alt_facts = _monash_prior_english(profile, start, course_sid, sid)
            inputs.update(alt_facts)
            result['alternative_english_source_url'] = COURSES[code][3]
    if code in ('unsw_cs','unsw_mit') and _trusted(*UNSW_POLICY, sources):
        sid = UNSW_POLICY[0]; source_ids.add(sid)
        start = parse_iso_date(context.get('commencement_date'))
        if start and 1900 <= start.year < 2028:
            alt, alt_facts = _unsw_prior_english(profile,start,sid)
            inputs.update(alt_facts)
            result['alternative_english_source_url'] = UNSW_POLICY[1]
    if code in SECONDARY_ENTRY:
        year, sid, url, routes = SECONDARY_ENTRY[code]
        if _trusted(sid, url, sources):
            result['academic_entry_component'] = _secondary_entry_component(code, profile, context)
            result['academic_entry_source_url'] = url
            result['academic_entry_cycle'] = str(year)
            result['academic_entry_scope'] = 'Selected published secondary-entry score component only; not full admission. Other qualifications, prerequisites and institutional recognition require review.'
    if code == 'monash_c2001' and _trusted(SECONDARY_ENTRY[code][1], SECONDARY_ENTRY[code][2], sources):
        result['subject_prerequisite_component'] = _monash_ib_math_component(profile, context)
        result['subject_prerequisite_source_url'] = SECONDARY_ENTRY[code][2]
    if code == '5612' and _trusted(*GRIFFITH_MIT_DEGREE, sources):
        sid = GRIFFITH_MIT_DEGREE[0]
        degree_rules = [{'operator':'any','rules':[_leaf('completed_'+level, True, sid, 'Completed '+level+' qualification (recognition still requires review)') for level in ('bachelor','master','research_master','phd')]}]
        degree_facts = {'completed_'+level:resolve_completed_degree(profile, {'degree_level':level}) for level in ('bachelor','master','research_master','phd')}
        result['academic_entry_component'] = evaluate_verified_tree(degree_rules, degree_facts, lambda p,r:p.get(r['field']), {sid})
        result['academic_entry_source_url'] = GRIFFITH_MIT_DEGREE[1]
        result['academic_entry_scope'] = 'Completed qualification component only; institutional recognition and other entry routes remain unconfirmed.'
    if code == 'unsw_mit' and _trusted(*UNSW_MIT_ACADEMIC, sources):
        result['academic_entry_component'] = _unsw_mit_grade_component(profile)
        result['academic_entry_source_url'] = UNSW_MIT_ACADEMIC[1]
    if alt:
        result['alternative_english_component'] = evaluate_verified_tree(alt, inputs, lambda p,r:p.get(r['field']), source_ids)
    if combined or alt:
        # Other accepted routes, discretionary exemptions, test delivery mode,
        # and documentary verification remain outside this partial check.
        branches = ([{'operator':'any','rules':combined}] if combined else []) + ([{'operator':'all','rules':alt}] if alt else [])
        # Explicit unknown alternative prevents failed reviewed routes from
        # becoming a full English failure. A satisfied branch means only that
        # one reviewed set of declared facts meets its published conditions.
        sid = policy[0] if policy and policy[0] in source_ids else next(iter(sorted(source_ids)))
        branches.append(_leaf('other_english_pathways_not_assessed',True,sid,'Other accepted pathways not assessed'))
        result['reviewed_english_pathways'] = evaluate_verified_tree([{'operator':'any','rules':branches}], inputs, lambda p,r:p.get(r['field']), source_ids)
    return result


MONASH_IB_ENGLISH = {'a_literature_sl':4,'a_language_literature_sl':4,'literature_performance_sl':4,'literary_arts_sl':4,'ab_sl':4,'b_sl':4,'a_literature_hl':3,'a_language_literature_hl':3,'b_hl':3}


def _monash_prior_english(profile, start, course_sid, timing_sid):
    """Two source-reviewed prior-study routes, using only declared facts.

    For the tertiary route restrict to completed Australian bachelor or higher;
    no foreign AQF equivalence is assumed. Other pathways remain unassessed.
    """
    facts, branches = {}, []
    history = profile.get('academic_history')
    rows = [r for r in history if isinstance(r,dict) and r.get('status')=='completed'] if isinstance(history,list) else []
    for i,r in enumerate(rows,1):
        prefix = f'monash_prior_{i}_'
        if r.get('degree_level') == 'high_school' and r.get('secondary_qualification') == 'ib_diploma':
            subject = r.get('ib_english_subject')
            facts[prefix+'ib_english_subject'] = subject if isinstance(subject,str) and subject in MONASH_IB_ENGLISH else None
            facts[prefix+'ib_english_grade'] = _score(r.get('ib_english_grade'),7,minimum=1)
            checks = [{'operator':'any','rules':[{'operator':'all','rules':[_leaf(prefix+'ib_english_subject',kind,course_sid,'IB English '+kind),_leaf(prefix+'ib_english_grade',grade,course_sid,'IB English subject grade','minimum')]} for kind,grade in MONASH_IB_ENGLISH.items()]}]
        elif r.get('degree_level') in ('bachelor','master','research_master','phd') and str(r.get('award_country') or '').strip().casefold() == 'australia':
            years = numeric_score(r.get('english_medium_full_time_years'))
            facts[prefix+'english_years'] = years if years is not None and 0<=years<=100 else None
            facts[prefix+'institution_english'] = _declared_bool(r.get('institution_english_all_aspects'))
            checks = [_leaf(prefix+'english_years',.5,course_sid,'Full-time English-medium tertiary study years','minimum'),_leaf(prefix+'institution_english',True,course_sid,'English used for instruction, communication and assessment throughout the institution')]
        else:
            continue
        completion = parse_iso_date(r.get('completion_date'))
        facts[prefix+'completed_date'] = _date_number(completion)
        checks.extend([_leaf(prefix+'completed_date',_date_number(_years_before(start,3)),timing_sid,'Standard prior-study date (YYYYMMDD)','minimum'),_leaf(prefix+'completed_date',_date_number(start),timing_sid,'Study completed before commencement','maximum')])
        branches.append({'operator':'all','rules':checks})
    return ([{'operator':'any','rules':branches}] if branches else []), facts


def _unsw_prior_english(profile, start, sid):
    """Completed bachelor/higher at WHED-listed English-only institution,
    within five years: common sufficient reviewed branch for both backgrounds.
    No claim that a self-declaration verifies the WHED entry itself.
    """
    history = profile.get('academic_history')
    rows = [r for r in history if isinstance(r,dict) and r.get('status')=='completed' and r.get('degree_level') in ('bachelor','master','research_master','phd')] if isinstance(history,list) else []
    facts, branches = {}, []
    for i,r in enumerate(rows,1):
        prefix = f'unsw_prior_{i}_'
        facts[prefix+'whed_sole_english'] = _declared_bool(r.get('whed_sole_english'))
        facts[prefix+'completed_date'] = _date_number(parse_iso_date(r.get('completion_date')))
        branches.append({'operator':'all','rules':[_leaf(prefix+'whed_sole_english',True,sid,'Institution listed in WHED with English as sole language of instruction (self-reported)'),_leaf(prefix+'completed_date',_date_number(_years_before(start,5)),sid,'Completed degree within five years (YYYYMMDD)','minimum'),_leaf(prefix+'completed_date',_date_number(start),sid,'Degree completed by commencement','maximum')]})
    return ([{'operator':'any','rules':branches}] if branches else []), facts


def compare_programme_language(baseline: dict, scenario: dict) -> list[dict]:
    """Separate route-level What-if; never infer a selected course or change an award verdict."""
    degrees = tuple(declared_target_degree(p) for p in (baseline, scenario))
    if (degrees[0] == degrees[1]
            and all(same_json_fact(baseline.get(k), scenario.get(k)) for k in ('language_certificates', 'programme_contexts', 'academic_history', 'academic_tests'))
            and maastricht_programme_fact(baseline, allow_legacy_readiness=True) == maastricht_programme_fact(scenario, allow_legacy_readiness=True)):
        return []
    rows = []
    for code, (degree, awards, *_rest) in COURSES.items():
        # Keep the union of routes relevant to either snapshot. The readiness
        # service explicitly marks an out-of-degree side as not evaluated.
        if degree not in degrees:
            continue
        # Same published score policy for all associated awards; compare once.
        sid = sorted(awards)[0]
        def assess(p):
            contexts = p.get('programme_contexts')
            # Stored by exact course code, never borrowed from another course.
            context = contexts.get(code) if isinstance(contexts, dict) else None
            return evaluate_academic_readiness(sid, p, code, context) if isinstance(context, dict) else evaluate_academic_readiness(sid, p, code)
        before, after = (assess(p) for p in (baseline, scenario))
        component_keys = ('standard_dated_score_component','alternative_english_component','reviewed_english_pathways','academic_entry_component','academic_entry_grade_component','subject_prerequisite_component')
        comparisons = {key: {'baseline': before.get(key, _empty_component()), 'scenario': after.get(key, _empty_component())} for key in component_keys}
        # Research qualification policies differ by award, even for the same programme.
        for research_id in sorted(awards & RESEARCH_AWARDS):
            pair = [before, after] if research_id == sid else [evaluate_academic_readiness(research_id, p, code) for p in (baseline,scenario)]
            comparisons['research_qualification_'+research_id] = {'baseline':pair[0].get('research_qualification_component',_empty_component()),'scenario':pair[1].get('research_qualification_component',_empty_component())}
            comparisons['research_standard_pathways_'+research_id] = {'baseline':pair[0].get('research_standard_pathways',_empty_component()),'scenario':pair[1].get('research_standard_pathways',_empty_component())}
        rows.append({'course_code': code, 'course_name': COURSE_NAMES[code], 'scholarship_ids': sorted(awards),
                     'baseline': before['language_score_component'], 'scenario': after['language_score_component'],
                     'programme_source_url': after.get('programme_source_url') or before.get('programme_source_url'), 'language_policy_source_url': after.get('language_policy_source_url') or before.get('language_policy_source_url'),
                     'scope': 'hypothetical_programme_score_only', 'scholarship_verdict_changed': False,
                     'academic_entry_source_url': after.get('academic_entry_source_url') or before.get('academic_entry_source_url'),
                     'reviewed_component_comparisons': comparisons,
                     'baseline_entry_review': before.get('programme_entry_review'), 'scenario_entry_review': after.get('programme_entry_review'),
                     'baseline_route_status': before.get('programme_route_status'), 'scenario_route_status': after.get('programme_route_status'),
                     'baseline_profile_context_conflicts': before.get('profile_context_conflicts', []), 'scenario_profile_context_conflicts': after.get('profile_context_conflicts', []),
                     'baseline_language_report_conflicts': before.get('language_report_conflicts', []), 'scenario_language_report_conflicts': after.get('language_report_conflicts', []),
                     'baseline_derived_language_facts': before.get('derived_language_facts', []), 'scenario_derived_language_facts': after.get('derived_language_facts', [])})
    if any(declared_target_degree(p)=='master_coursework' and maastricht_programme_fact(p, allow_legacy_readiness=True)=='MSc Health and Digital Transformation' for p in (baseline,scenario)):
        before,after = (evaluate_academic_readiness(MAASTRICHT,p,'maastricht_hdt') for p in (baseline,scenario))
        rows.append({'course_code':'maastricht_hdt','course_name':'Maastricht MSc Health and Digital Transformation','scholarship_ids':[MAASTRICHT], 'baseline':before['language_score_component'],'scenario':after['language_score_component'],'programme_source_url':after.get('programme_source_url') or before.get('programme_source_url'),'scope':'hypothetical_reviewed_components_only','scholarship_verdict_changed':False,'baseline_entry_review':before.get('programme_entry_review'),'scenario_entry_review':after.get('programme_entry_review'),'baseline_route_status':before.get('programme_route_status'),'scenario_route_status':after.get('programme_route_status'),'reviewed_component_comparisons':{k:{'baseline':before.get(k,_empty_component()),'scenario':after.get(k,_empty_component())} for k in ('academic_entry_component','maastricht_gre_score_component')}})
    return rows


def readiness_steps(result):
    """Guidance from returned Prolog components, not another eligibility engine.

    Do not walk failed leaves inside a satisfied OR. A failed partial route
    suggests review, never automatic rejection or a promised improvement.
    """
    steps = []
    for key, label in [('academic_entry_component', 'Review academic entry'), ('academic_entry_grade_component','Review typical degree classification (alternative or lower-grade consideration may be available)'), ('subject_prerequisite_component','Review subject prerequisites'), ('research_standard_pathways','Review standard research qualification pathways'), ('research_qualification_component','Review research qualification grade component'),
                       ('reviewed_english_pathways', 'Review accepted English pathways'),
                       ('standard_dated_score_component', 'Review ordinary certificate scores and dates'),
                       ('language_score_component', 'Review certificate score thresholds')]:
        # A satisfied reviewed alternative means ordinary score/timing failures
        # are not mandatory improvement targets. Full evidence still unknown.
        if key in ('standard_dated_score_component','language_score_component') and result.get('reviewed_english_pathways',{}).get('reasoning_engine')=='swi_prolog':
            continue
        if key == 'language_score_component' and result.get('standard_dated_score_component',{}).get('reasoning_engine') == 'swi_prolog':
            continue
        if key == 'research_qualification_component' and result.get('research_standard_pathways',{}).get('reasoning_engine') == 'swi_prolog':
            continue
        c = result.get(key)
        if not isinstance(c, dict) or c.get('reasoning_engine') != 'swi_prolog':
            continue
        if c.get('status') in ('violated', 'unknown'):
            steps.append({'component': key, 'status': c['status'], 'action': label,
                          'scope': 'reviewed_component_only', 'conditions': c.get('conditions', [])})
    steps.append({'component':'full_admission', 'status':'unknown',
                  'action':'Review any remaining programme conditions and, when applying, consult the university', 'scope':'manual_review'})
    return steps


def declared_secondary_route(profile, routes):
    """Recognize an unambiguous declared diploma, not an admission verdict.

    If the student has another supported test route, require a choice instead
    of picking one route on their behalf. No GPA or nationality substitution.
    """
    history = profile.get('academic_history')
    schools = [r for r in history if isinstance(r, dict) and r.get('degree_level') == 'high_school'] if isinstance(history, list) else []
    if len(schools) != 1:
        return None
    r = schools[0]
    route = {'ib_diploma': 'ib', 'vietnam_diploma': 'vietnam'}.get(r.get('secondary_qualification')) if isinstance(r.get('secondary_qualification'), str) else None
    if route == 'vietnam' and str(r.get('award_country') or '').strip().casefold() not in ('vietnam', 'viet nam', 'việt nam'):
        return None
    tests = profile.get('academic_tests')
    if isinstance(tests, list) and any(isinstance(t, dict) and isinstance(t.get('exam'), str) and t['exam'].lower() in {'sat', 'act'} & set(routes) for t in tests):
        return None
    return route if route in routes else None


def _secondary_entry_component(code, profile, context):
    """Compare a single selected published entry-score route in the exact cycle.

    Facts are declaration data, not admissions decisions. The only threshold
    evaluator is the verified SWI-Prolog tree. Other routes are not rejected.
    """
    year, sid, _url, routes = SECONDARY_ENTRY[code]
    start = parse_iso_date(context.get('commencement_date'))
    route = context.get('secondary_entry_route')
    if not start or start.year != year or not isinstance(route,str) or route not in routes:
        return evaluate_verified_tree([_leaf('secondary_route_and_cycle',True,sid,f'Select a reviewed score route and {year} commencement')],{},lambda p,r:p.get(r['field']),{sid})
    history = profile.get('academic_history')
    schools = [r for r in history if isinstance(r,dict) and r.get('degree_level')=='high_school'] if isinstance(history,list) else []
    # Do not infer which of multiple high-school records is the intended one.
    record = schools[0] if len(schools)==1 else {}
    finished = {'completed':True,'in_progress':False}.get(record.get('status')) if isinstance(record.get('status'),str) else None
    completion = parse_iso_date(record.get('completion_date'))
    facts = {'secondary_completed':finished, 'secondary_completion_date':_date_number(completion)}
    rules = [_leaf('secondary_completed',True,sid,'Completed secondary qualification'),
             _leaf('secondary_completion_date',_date_number(start),sid,'Qualification completed by commencement','maximum')]
    score = None
    if route == 'vietnam':
        country = str(record.get('award_country') or '').strip().casefold()
        # These three score definitions are deliberately distinct. Never use
        # the generic degree GPA or a different institution's average.
        field = {'monash_c2001':'vn_grade12_all_average','deakin_cs':'vn_deakin_diploma_score','1534':'vn_griffith_four_subject_average'}[code]
        facts['secondary_vietnam_diploma'] = True if record.get('secondary_qualification')=='vietnam_diploma' and country in ('vietnam','viet nam','việt nam') else None
        rules.append(_leaf('secondary_vietnam_diploma',True,sid,'Vietnamese upper-secondary graduation diploma'))
        value = numeric_score(record.get(field))
        score = value if facts['secondary_vietnam_diploma'] is True and value is not None and 0<=value<=10 else None
        label = {'monash_c2001':'All Grade 12 subject average /10','deakin_cs':'Vietnam high school diploma entry score /10 (Deakin basis)','1534':'Grade 12 four academic subject average /10'}[code]
    elif route == 'ib':
        facts['secondary_ib_diploma'] = True if record.get('secondary_qualification')=='ib_diploma' else None
        rules.append(_leaf('secondary_ib_diploma',True,sid,'Final awarded IB Diploma'))
        score = _score(record.get('ib_diploma_points'),45) if facts['secondary_ib_diploma'] is True else None
        label = 'Final IB Diploma total points /45'
    else:
        # These are explicitly academic test SCORE components, not alternative
        # English evidence. No institutional approval is inferred.
        tests = profile.get('academic_tests')
        reports = [r for r in tests if isinstance(r,dict) and r.get('exam')==route.upper()] if isinstance(tests,list) else []
        valid = []
        for r in reports:
            day = consistent_report_date(r)
            if not day or day>start:
                continue
            if route=='sat' and day<date(2016,3,1):
                continue
            if code=='monash_c2001':
                keys = ('sat_reading_writing','sat_math') if route=='sat' else ('act_math','act_english','act_reading')
                vals = [_score(r.get(k),800,step=10,minimum=200) if route=='sat' else _score(r.get(k),36,minimum=1) for k in keys]
                if all(v is not None for v in vals):
                    reported = numeric_score(r.get('score'))
                    if route=='sat' and r.get('score') not in (None,'') and reported != sum(vals):
                        continue
                    valid.append(vals)
            else:
                if route == 'sat':
                    v = _score(r.get('score'),1600,step=10,minimum=400)
                    sections = [_score(r.get(k),800,step=10,minimum=200) for k in ('sat_reading_writing','sat_math')]
                    known = sum(n for n in sections if n is not None)
                    lower, upper = known + 200 * sections.count(None), known + 800 * sections.count(None)
                    # SAT total is the same-report section sum, not an
                    # institutional superscore. No cross-report substitution.
                    if r.get('score') in (None, '') and lower == upper:
                        v = lower
                    if v is not None and lower <= v <= upper:
                        valid.append(v)
                else:
                    v = _score(r.get('score'),36,minimum=1)
                    if v is not None:
                        valid.append(v)
        if valid and len(valid)==len(reports):
            if code=='monash_c2001':
                total = sum(max(v[i] for v in valid) for i in range(len(valid[0])))
                score = total if route=='sat' else int(total/3+0.5)
            elif len(valid)==1:
                # Do not assume UNSW combines multiple sittings.
                score = valid[0]
        label = ('Monash best-section SAT total /1600' if route=='sat' else 'Monash best Math, English, Reading ACT average /36') if code=='monash_c2001' else ('UNSW SAT total /1600 (single report)' if route=='sat' else 'UNSW ACT composite /36 (single report)')
    facts['secondary_entry_score'] = score
    rules.append(_leaf('secondary_entry_score',routes[route],sid,label,'minimum'))
    return evaluate_verified_tree(rules,facts,lambda p,r:p.get(r['field']),{sid})


def _monash_ib_math_component(profile, context):
    year, sid, _, _ = SECONDARY_ENTRY['monash_c2001']
    start = parse_iso_date(context.get('commencement_date'))
    if not start or start.year != year or context.get('secondary_entry_route') != 'ib':
        return _empty_component()
    history = profile.get('academic_history')
    schools = [r for r in history if isinstance(r,dict) and r.get('degree_level')=='high_school'] if isinstance(history,list) else []
    r = schools[0] if len(schools)==1 else {}
    comparable = r.get('secondary_qualification')=='ib_diploma' and r.get('status')=='completed'
    subject = r.get('ib_math_subject') if comparable and r.get('ib_math_subject') in ('aa_sl','aa_hl','ai_hl','ai_sl') else None
    facts = {'ib_math_subject':subject,'ib_math_grade':_score(r.get('ib_math_grade'),7,minimum=1) if subject else None}
    branches = [{'operator':'all','rules':[_leaf('ib_math_subject',kind,sid,label),_leaf('ib_math_grade',minimum,sid,'IB Mathematics subject grade','minimum')]} for kind,minimum,label in [('aa_sl',4,'Analysis and Approaches SL'),('aa_hl',3,'Analysis and Approaches HL'),('ai_hl',3,'Applications and Interpretations HL')]]
    return evaluate_verified_tree([{'operator':'any','rules':branches}],facts,lambda p,r:p.get(r['field']),{sid})


def _native_griffith_master_record(record):
    """An exact awarding institution; a supplied incompatible country blocks reuse."""
    if not isinstance(record, dict) or record.get('degree_level') not in ('master', 'research_master') or record.get('status') != 'completed':
        return False
    institution = record.get('institution')
    country = record.get('award_country')
    return (isinstance(institution, str) and institution.strip().casefold() == 'griffith university'
            and (country in (None, '') or (isinstance(country, str) and country.strip().casefold() in ('australia', 'au'))))


def _research_qualification_component(profile, *, first_class=False):
    """Reviewed Griffith Class I / IIA master's-equivalence grade component only.

    A Griffith-awarded completed master's with grades explicitly on Griffith's
    7-point scale can provide comparable operands. The university determines
    research significance, AQF equivalence and alternative pathways. No
    cross-scale conversion or overall Honours decision is made.
    """
    sid = GRIFFITH_EQUIVALENCE[0]
    history = profile.get('academic_history')
    rows = [r for r in history if isinstance(r,dict) and r.get('status')=='completed' and r.get('degree_level') in ('master','research_master')] if isinstance(history,list) else []
    facts, branches = {}, []
    for i,r in enumerate(rows,1):
        if not _native_griffith_master_record(r):
            continue
        prefix = f'griffith_master_{i}_'
        for key,scale in [('gpa','gpa_scale'),('thesis_grade','thesis_grade_scale')]:
            # Scores may have arbitrary decimal precision; the original scale is essential.
            value = numeric_score(r.get(key))
            facts[prefix+key] = value if numeric_score(r.get(scale))==7 and value is not None and 0<=value<=7 else None
        branches.append({'operator':'all','rules':[_leaf(prefix+'gpa',6 if first_class else 5.5,sid,'Griffith Master GPA (7-point scale)','minimum'),_leaf(prefix+'thesis_grade',6,sid,'Griffith examined research grade (7-point scale)','minimum')]})
    if not branches:
        branches.append(_leaf('comparable_griffith_master',True,sid,'Comparable completed Griffith master grade record required'))
    return evaluate_verified_tree([{'operator':'any','rules':branches}],facts,lambda p,r:p.get(r['field']),{sid})


def _griffith_standard_research_paths(profile, *, first_class=False):
    """Direct Australian AQF8 Honours or scoped Griffith master's standard route.

    The 40CP/one FTE semester is the usual pathway, not a universal hard
    cutoff; shorter research components or experience are university review.
    Scores and research duration must belong to the same degree record.
    """
    sid = GRIFFITH_EQUIVALENCE[0]
    history = profile.get('academic_history')
    rows = [r for r in history if isinstance(r,dict) and r.get('status')=='completed'] if isinstance(history,list) else []
    facts, branches = {}, []
    for i,r in enumerate(rows,1):
        prefix = f'griffith_standard_{i}_'
        if r.get('degree_level') == 'bachelor' and str(r.get('award_country') or '').strip().casefold() == 'australia':
            facts[prefix+'aqf8_honours'] = _declared_bool(r.get('australian_aqf8_honours'))
            raw = str(r.get('honours_classification') or '').strip().casefold()
            classes = {'class i':'I','first class':'I','first class honours':'I','first-class honours':'I','class iia':'IIA','class 2a':'IIA','honours 2a':'IIA','upper second class':'IIA','class iib':'IIB','class 2b':'IIB','lower second class':'IIB','class iii':'III','third class':'III'}
            facts[prefix+'honours_class'] = classes.get(raw)
            branches.append({'operator':'all','rules':[_leaf(prefix+'aqf8_honours',True,sid,'Completed Australian AQF Level 8 Bachelor Honours'),_leaf(prefix+'honours_class',['I'] if first_class else ['I','IIA'],sid,'Awarded Honours classification','one_of')]})
        elif _native_griffith_master_record(r):
            for key,scale in [('gpa','gpa_scale'),('thesis_grade','thesis_grade_scale')]:
                v = numeric_score(r.get(key)); facts[prefix+key] = v if v is not None and 0<=v<=7 and numeric_score(r.get(scale))==7 else None
            for key in ('research_component_cp','research_component_fte_semesters'):
                v = numeric_score(r.get(key)); facts[prefix+key] = v if v is not None and v>=0 else None
            facts[prefix+'examined_independent_research'] = _declared_bool(r.get('examined_independent_research'))
            branches.append({'operator':'all','rules':[_leaf(prefix+'gpa',6 if first_class else 5.5,sid,'Griffith Master GPA /7','minimum'),_leaf(prefix+'thesis_grade',6,sid,'Examined research grade /7','minimum'),{'operator':'any','rules':[_leaf(prefix+'research_component_cp',40,sid,'Griffith research component credit points (usual route)','minimum'),_leaf(prefix+'research_component_fte_semesters',1,sid,'Full-time equivalent research semesters/trimesters (usual route)','minimum')]},_leaf(prefix+'examined_independent_research',True,sid,'Major supervised essentially independent research output formally examined')]})
    if not branches:
        branches = [_leaf('griffith_standard_qualification_record',True,sid,'Comparable completed qualification for standard reviewed routes')]
    return evaluate_verified_tree([{'operator':'any','rules':branches}],facts,lambda p,r:p.get(r['field']),{sid})


def direct_griffith_honours_fact(profile, *, first_class=False):
    """Positive-only, source-gated fact for the *direct* Honours award clause.

    Use the same reviewed Prolog pathway as academic readiness; never infer
    a negative from incomplete academic history or an unreviewed equivalent.
    Master's equivalence/Dean discretion remains a separate declared fact.
    """
    history = profile.get('academic_history')
    if not isinstance(history, list):
        return None
    direct = [r for r in history if isinstance(r, dict)
              and r.get('degree_level') == 'bachelor'
              and r.get('status') == 'completed'
              and str(r.get('award_country') or '').strip().casefold() == 'australia'
              and _declared_bool(r.get('australian_aqf8_honours')) is True
              and isinstance(r.get('honours_classification'), str)
              and r['honours_classification'].strip()]
    sources = get_verified_sources()
    if not direct or not _trusted(*GRIFFITH_EQUIVALENCE, sources):
        return None
    if next(r for r in sources if r.get('id') == GRIFFITH_EQUIVALENCE[0]).get('country') != 'Australia':
        return None
    result = _griffith_standard_research_paths({'academic_history': direct}, first_class=first_class)
    return True if result.get('reasoning_engine') == 'swi_prolog' and result.get('status') == 'satisfied' else None


def griffith_master_qualification_fact(profile, *, first_class=False):
    """Reuse the published standard *native Griffith Master* pathway.

    The HDR equivalence page explicitly covers scholarship qualifications.
    Positive proof from the same degree's GPA, examined research grade and
    normal research component is sufficient for this limited fact. Other
    universities, smaller/ungraded components and discretionary equivalence
    remain unknown, not false. Never equate this with admission or an award.
    """
    history = profile.get('academic_history')
    if not isinstance(history, list):
        return None
    rows = [r for r in history if _native_griffith_master_record(r)]
    sources = get_verified_sources()
    if not rows or not _trusted(*GRIFFITH_EQUIVALENCE, sources):
        return None
    if next(r for r in sources if r.get('id') == GRIFFITH_EQUIVALENCE[0]).get('country') != 'Australia':
        return None
    result = _griffith_standard_research_paths({'academic_history': rows}, first_class=first_class)
    return True if result.get('reasoning_engine') == 'swi_prolog' and result.get('status') == 'satisfied' else None


def _unsw_mit_grade_component(profile):
    """Published WAM component only, not a decision of AQF equivalence.

    A reported WAM must be on the UNSW-comparable basis; a generic GPA
    or percentage is not assumed comparable. The non-211 exception is explicit.
    """
    sid = UNSW_MIT_ACADEMIC[0]
    r = _single_completed_bachelor(profile)
    country = str(r.get('award_country') or '').strip().casefold()
    category = r.get('unsw_wam_basis')
    # Only allow ordinary threshold when the applicant explicitly reports a
    # comparable WAM and a non-Chinese or confirmed 211 qualification.
    china = country in ('china','pr china','people\'s republic of china','prc','mainland china')
    group = None
    if country and category == 'ordinary' and not china:
        group = 'ordinary'
    elif china and category in ('china_211','china_non_211'):
        group = category
    value = numeric_score(r.get('unsw_comparable_wam'))
    facts = {'unsw_wam_group': group, 'unsw_wam': value if value is not None and 0<=value<=100 else None}
    if group is None:
        facts['unsw_wam'] = None
    rules = [{'operator':'any','rules':[
        {'operator':'all','rules':[_leaf('unsw_wam_group',['ordinary','china_211'],sid,'Standard WAM threshold group','one_of'),_leaf('unsw_wam',65,sid,'Comparable weighted average mark (%)','minimum')]},
        {'operator':'all','rules':[_leaf('unsw_wam_group','china_non_211',sid,'Non-211 Chinese qualification'),_leaf('unsw_wam',70,sid,'Comparable weighted average mark (%)','minimum')]}]}]
    return evaluate_verified_tree(rules,facts,lambda p,r:p.get(r['field']),{sid})



# Published annual fee references, not inferred personal liability.
TUITION_REFERENCES = {'5612': (45500, 'AUD', '2027', 'indicative annual full-time tuition (80 credit points)', 'international fee', 'src_griffith_mit_tuition_2027_310', 'https://www.griffith.edu.au/study/degrees/master-of-information-technology-5612?location=intl&pathway=nsl'), 'unsw_cs': (61000, 'AUD', '2026', 'indicative first full-time year (tuition only)', 'international fee', 'src_unsw_cs_tuition_2026_309', 'https://www.unsw.edu.au/study/undergraduate/bachelor-of-computer-science?studentType=International'), 'unsw_mit': (63000, 'AUD', '2026', 'indicative first full-time year (tuition only)', 'international fee', 'src_unsw_mit_tuition_2026_309', 'https://www.unsw.edu.au/study/postgraduate/master-of-information-technology?studentType=International'), 'monash_c2001': (58940, 'AUD', '2027', 'standard annual full-time load (48 credit points)', 'international fee', 'src_monash_tuition_2027_308', 'https://www.monash.edu/study/courses/find-a-course/computer-science-c2001?international=true'), 'bristol_cs_conversion': (37300, 'GBP', '2027', 'annual full-time tuition', 'overseas fee', 'src_bristol_tuition_2027_308', 'https://www.bristol.ac.uk/study/postgraduate/taught/msc-computer-science-conversion/'), 'deakin_mit': (45800, 'AUD', '2027', 'estimated first full-time year (8 credit points)', 'international fee', 'src_deakin_mit_tuition_2027_308', 'https://www.deakin.edu.au/course/master-information-technology-international'), 'maastricht_hdt': (25500, 'EUR', '2027/28', 'annual full-time tuition', 'institutional fee, generally non-EU/EEA; not citizenship-only', 'src_maastricht_tuition_2027_308', 'https://www.maastrichtuniversity.nl/education/master/programmes/health-and-digital-transformation/tuition-fees'), 'deakin_cs': (43800, 'AUD', '2027', 'estimated first full-time year', 'international fee', 'src_deakin_cs_s306_2027_20261213', 'https://www.deakin.edu.au/course/bachelor-computer-science-international')}

def programme_tuition_reference(code, sources):
    row = TUITION_REFERENCES.get(code)
    if row is None:
        return None
    amount,currency,cycle,period,category,sid,url = row
    if not _trusted(sid,url,sources):
        return None
    return dict(amount=amount,currency=currency,cycle=cycle,period=period,fee_category=category,source_id=sid,source_url=url)

def released_programme_routes(sources=None):
    """Single shared index of the reviewed routes for the final ten awards.

    These are candidate programme links, not comprehensive programme catalog
    entries, application availability, eligibility or guaranteed funding.
    """
    from .verified_catalog import final_submission_ids, get_verified_scholarships
    sources = get_verified_sources() if sources is None else sources
    ids = set(final_submission_ids())
    catalog = {r['id']:r for r in get_verified_scholarships()}
    released = {sid for sid in ids if catalog[sid].get('verification',{}).get('eligibility_automation_ready') is True}
    out = []
    for code,(degree,awards,sid,url,family) in COURSES.items():
        if not _trusted(sid,url,sources):
            continue
        programme_sid, programme_url = (BRISTOL_COURSE_SOURCE, BRISTOL_COURSE_URL) if family=='bristol' else UNSW_COURSE_SOURCES[code] if family=='unsw' else (sid,url)
        if not _trusted(programme_sid,programme_url,sources,allow_partial=family=='bristol'):
            continue
        linked = sorted(awards & released)
        if linked:
            out.append({'code':code,'name':COURSE_NAMES[code],'degree':degree,'scholarship_ids':linked,
                        'programme_source_id':programme_sid,'programme_url':programme_url,'language_source_id':sid,
                        'country':catalog[linked[0]]['country'],'score_route':True,
                        'secondary_entry': {'year': SECONDARY_ENTRY[code][0], 'routes': list(SECONDARY_ENTRY[code][3]), 'source_id': SECONDARY_ENTRY[code][1], 'source_url': SECONDARY_ENTRY[code][2]} if code in SECONDARY_ENTRY and _trusted(SECONDARY_ENTRY[code][1],SECONDARY_ENTRY[code][2],sources) else None,'scope':'candidate_only', 'funding_guaranteed':False,
                        'tuition_reference':programme_tuition_reference(code,sources)})
    from pathlib import Path
    import json
    roster = json.loads((Path(__file__).resolve().parents[2]/'data/verified/maastricht_2027_programmes.json').read_text())
    if MAASTRICHT in released and roster.get('cycle')=='2027/2028' and 'MSc Health and Digital Transformation' in roster.get('programmes',[]) and _trusted(MAASTRICHT_SOURCE,MAASTRICHT_URL,sources):
        out.append({'code':'maastricht_hdt','name':'Maastricht MSc Health and Digital Transformation','degree':'master_coursework','scholarship_ids':[MAASTRICHT],
                    'programme_source_id':MAASTRICHT_SOURCE,'programme_url':MAASTRICHT_URL,'language_source_id':None,'country':'Netherlands','score_route':False,'scope':'candidate_only','funding_guaranteed':False,'tuition_reference':programme_tuition_reference('maastricht_hdt',sources)})
    return out
