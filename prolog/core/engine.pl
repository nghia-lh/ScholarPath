
:- use_module(library(http/json)).
:- use_module(library(lists)).
:- use_module(scholarship_rules).

% ============================================================
% SCHOLARPATH - PROLOG JSON ADAPTER
%
% Responsibility:
% 1. Read JSON input
% 2. Call the unified Prolog reasoning core
% 3. Return JSON output
%
% No independent eligibility logic belongs here.
% ============================================================


main :-
    json_read_dict(user_input, Input),

    (
        get_dict(profile, Input, Profile),
        is_dict(Profile)
    ->
        true
    ;
        Profile = _{}
    ),

    (
        get_dict(requirements, Input, Requirements),
        is_list(Requirements)
    ->
        true
    ;
        Requirements = []
    ),

    maplist(
        check_json_requirement(Profile),
        Requirements,
        Checks
    ),

    maplist(check_status, Checks, Statuses),

    scholarship_rules:combine_results(
        and, Statuses, OverallStatus
    ),

    overall_label(
        OverallStatus, Overall
    ),

    findall(
        Id,
        (
            member(Check, Checks),
            Check.status \== "satisfied",
            Id = Check.id
        ),
        Missing
    ),

    Reply = _{
        status: Overall,
        checks: Checks,
        missing_or_failed: Missing
    },

    json_write_dict(
        current_output,
        Reply,
        [width(0)]
    ),

    nl.


% ------------------------------------------------------------
% Evaluate an individual requirement through Prolog core
% ------------------------------------------------------------

check_json_requirement(Profile, Requirement, Result) :-
    (
        is_dict(Requirement),
        get_dict(expr, Requirement, Expr),
        get_dict(id, Requirement, Id)
    ->
        scholarship_rules:evaluate_expression(
            Profile, Expr, Decision
        ),

        Result = Decision.put(id, Id)
    ;
        Result = _{
            id: "invalid_requirement",
            status: "unknown",
            actual: null
        }
    ).


% ------------------------------------------------------------
% Status conversion for the legacy JSON API
% ------------------------------------------------------------

check_status(Check, Status) :-
    atom_string(Status, Check.status).


overall_label(satisfied, "eligible").
overall_label(violated, "ineligible").
overall_label(unknown, "unknown").
