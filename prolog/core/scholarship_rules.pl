
:- module(scholarship_rules, [
    check_requirement/3,
    combine_results/2,
    combine_results/3,
    evaluate_eligibility/3
]).

% ============================================================
% ScholarPath - Verified Eligibility Rules
%
% Three-valued reasoning:
%   satisfied
%   violated
%   unknown
%
% Missing applicant information is UNKNOWN, not VIOLATED.
% ============================================================

missing_value(Value) :-
    var(Value),
    !.
missing_value(unknown).
missing_value(null).
missing_value("").

% ------------------------------------------------------------
% Equality
% ------------------------------------------------------------

check_requirement(equals(_), Actual, unknown) :-
    missing_value(Actual),
    !.

check_requirement(equals(Expected), Actual, satisfied) :-
    Actual == Expected,
    !.

check_requirement(equals(_), _, violated).

% ------------------------------------------------------------
% Numeric minimum
% ------------------------------------------------------------

check_requirement(minimum(_), Actual, unknown) :-
    missing_value(Actual),
    !.

check_requirement(minimum(Min), Actual, satisfied) :-
    number(Min),
    number(Actual),
    Actual >= Min,
    !.

check_requirement(minimum(Min), Actual, violated) :-
    number(Min),
    number(Actual),
    Actual < Min,
    !.

check_requirement(minimum(_), _, unknown).

% ------------------------------------------------------------
% Numeric maximum
% ------------------------------------------------------------

check_requirement(maximum(_), Actual, unknown) :-
    missing_value(Actual),
    !.

check_requirement(maximum(Max), Actual, satisfied) :-
    number(Max),
    number(Actual),
    Actual =< Max,
    !.

check_requirement(maximum(Max), Actual, violated) :-
    number(Max),
    number(Actual),
    Actual > Max,
    !.

check_requirement(maximum(_), _, unknown).

% ------------------------------------------------------------
% Membership
% ------------------------------------------------------------

check_requirement(one_of(_), Actual, unknown) :-
    missing_value(Actual),
    !.

check_requirement(one_of(Allowed), Actual, satisfied) :-
    is_list(Allowed),
    memberchk(Actual, Allowed),
    !.

check_requirement(one_of(Allowed), _, violated) :-
    is_list(Allowed),
    !.

check_requirement(one_of(_), _, unknown).

% ------------------------------------------------------------
% AND - Three-valued logic
% ------------------------------------------------------------

combine_and(Results, violated) :-
    memberchk(violated, Results),
    !.

combine_and(Results, unknown) :-
    memberchk(unknown, Results),
    !.

combine_and([], unknown) :-
    !.

combine_and(_, satisfied).

% ------------------------------------------------------------
% OR - Three-valued logic
% ------------------------------------------------------------

combine_or(Results, satisfied) :-
    memberchk(satisfied, Results),
    !.

combine_or(Results, unknown) :-
    memberchk(unknown, Results),
    !.

combine_or([], unknown) :-
    !.

combine_or(_, violated).

% ------------------------------------------------------------
% Public combination predicates
% ------------------------------------------------------------

% Backwards-compatible AND interface.
combine_results(Results, Status) :-
    combine_and(Results, Status).

combine_results(and, Results, Status) :-
    combine_and(Results, Status).

combine_results(or, Results, Status) :-
    combine_or(Results, Status).

% ------------------------------------------------------------
% Legacy evaluation entry point
% ------------------------------------------------------------

evaluate_eligibility(Checks, Status, Details) :-
    maplist(evaluate_check, Checks, Details),
    maplist(check_status, Details, Results),
    combine_results(Results, Status).

evaluate_check(
    Requirement-Value,
    result(Requirement, Status)
) :-
    check_requirement(Requirement, Value, Status).

check_status(result(_, Status), Status).
