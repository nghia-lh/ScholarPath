
:- module(scholarship_rules, [
    check_requirement/3,
    combine_results/2,
    combine_results/3,
    evaluate_eligibility/3,
    evaluate_expression/3
]).

:- use_module(library(lists)).

% ============================================================
% SCHOLARPATH - UNIFIED SWI-PROLOG REASONING CORE
%
% Status: satisfied | violated | unknown
%
% This module owns:
% - Atomic requirement evaluation
% - Three-valued logic
% - Recursive expression evaluation
% - Explanation-tree calculation
%
% Empty requirements and missing data are UNKNOWN.
% Python must not replace UNKNOWN with SATISFIED.
% ============================================================


% ------------------------------------------------------------
% 1. Missing values
% ------------------------------------------------------------

missing_value(Value) :-
    var(Value), !.

missing_value(unknown).
missing_value(null).
missing_value(@(null)).
missing_value("").


% ------------------------------------------------------------
% 2. Atomic requirements - backward compatible API
% ------------------------------------------------------------

check_requirement(equals(_), Actual, unknown) :-
    missing_value(Actual), !.

check_requirement(equals(Expected), Actual, satisfied) :-
    Actual == Expected, !.

check_requirement(equals(_), _, violated).


check_requirement(minimum(_), Actual, unknown) :-
    missing_value(Actual), !.

check_requirement(minimum(Min), Actual, satisfied) :-
    number(Min),
    number(Actual),
    Actual >= Min, !.

check_requirement(minimum(Min), Actual, violated) :-
    number(Min),
    number(Actual),
    Actual < Min, !.

check_requirement(minimum(_), _, unknown).


check_requirement(maximum(_), Actual, unknown) :-
    missing_value(Actual), !.

check_requirement(maximum(Max), Actual, satisfied) :-
    number(Max),
    number(Actual),
    Actual =< Max, !.

check_requirement(maximum(Max), Actual, violated) :-
    number(Max),
    number(Actual),
    Actual > Max, !.

check_requirement(maximum(_), _, unknown).


check_requirement(one_of(_), Actual, unknown) :-
    missing_value(Actual), !.

check_requirement(one_of(Allowed), Actual, satisfied) :-
    is_list(Allowed),
    memberchk(Actual, Allowed), !.

check_requirement(one_of(Allowed), _, violated) :-
    is_list(Allowed), !.

check_requirement(one_of(_), _, unknown).


% ------------------------------------------------------------
% 3. Three-valued AND / OR
% ------------------------------------------------------------

combine_and([], unknown) :- !.

combine_and(Results, violated) :-
    memberchk(violated, Results), !.

combine_and(Results, satisfied) :-
    maplist(=(satisfied), Results), !.

combine_and(_, unknown).


combine_or([], unknown) :- !.

combine_or(Results, satisfied) :-
    memberchk(satisfied, Results), !.

combine_or(Results, violated) :-
    maplist(=(violated), Results), !.

combine_or(_, unknown).


combine_results(Results, Status) :-
    combine_and(Results, Status).

combine_results(and, Results, Status) :-
    combine_and(Results, Status).

combine_results(or, Results, Status) :-
    combine_or(Results, Status).


% ------------------------------------------------------------
% 4. Three-valued NOT / AT LEAST
% ------------------------------------------------------------

negate_status(satisfied, violated).
negate_status(violated, satisfied).
negate_status(unknown, unknown).


at_least_status(K, Statuses, unknown) :-
    (
        \+ integer(K)
    ;
        K < 0
    ;
        Statuses == []
    ),
    !.

at_least_status(K, Statuses, satisfied) :-
    include(=(satisfied), Statuses, Passed),
    length(Passed, Count),
    Count >= K, !.

at_least_status(K, Statuses, violated) :-
    include(=(satisfied), Statuses, Passed),
    include(=(unknown), Statuses, Unknown),
    length(Passed, PassCount),
    length(Unknown, UnknownCount),
    PassCount + UnknownCount < K, !.

at_least_status(_, _, unknown).


% ------------------------------------------------------------
% 5. Legacy eligibility evaluator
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


% ------------------------------------------------------------
% 6. JSON expression helpers
% ------------------------------------------------------------

profile_value(Profile, Field, Value) :-
    is_dict(Profile),
    (
        string(Field)
    ->
        atom_string(Key, Field)
    ;
        Key = Field
    ),
    atom(Key),
    get_dict(Key, Profile, Found),
    \+ missing_value(Found),
    !,
    Value = Found.


degree_order("high_school", 0).
degree_order("bachelor", 1).
degree_order("master", 2).
degree_order("phd", 3).


status_string(Status, Text) :-
    atom_string(Status, Text).


child_status(Child, Status) :-
    atom_string(Status, Child.status).


evaluate_child(Profile, Expression, Result) :-
    evaluate_expression(Profile, Expression, Result).


evaluate_children(Profile, Items, Children, Statuses) :-
    is_list(Items),
    !,
    maplist(
        evaluate_child(Profile),
        Items,
        Children
    ),
    maplist(child_status, Children, Statuses).

evaluate_children(_, _, [], [unknown]).


% ------------------------------------------------------------
% 7. Recursive JSON expressions
% ------------------------------------------------------------

evaluate_expression(Profile, Expr, Result) :-
    is_dict(Expr),
    get_dict(kind, Expr, Kind),
    memberchk(Kind, ["all", "any", "at_least"]),
    !,
    (
        get_dict(items, Expr, Items)
    ->
        true
    ;
        Items = []
    ),

    evaluate_children(
        Profile, Items, Children, Statuses
    ),

    (
        Kind == "all"
    ->
        combine_and(Statuses, Status)
    ;
        Kind == "any"
    ->
        combine_or(Statuses, Status)
    ;
        (
            get_dict(count, Expr, K)
        ->
            true
        ;
            K = -1
        ),
        at_least_status(K, Statuses, Status)
    ),

    status_string(Status, Text),

    Result = _{
        status: Text,
        expression: Expr,
        children: Children
    }.


evaluate_expression(Profile, Expr, Result) :-
    is_dict(Expr),
    get_dict(kind, Expr, "not"),
    !,

    (
        get_dict(item, Expr, ChildExpression)
    ->
        evaluate_expression(
            Profile, ChildExpression, Child
        ),
        child_status(Child, ChildStatus),
        negate_status(ChildStatus, Status),
        Children = [Child]
    ;
        Status = unknown,
        Children = []
    ),

    status_string(Status, Text),

    Result = _{
        status: Text,
        expression: Expr,
        children: Children
    }.


evaluate_expression(Profile, Expr, Result) :-
    is_dict(Expr),
    get_dict(kind, Expr, "degree_at_least"),
    !,

    (
        profile_value(Profile, degree_level, Actual)
    ->
        true
    ;
        Actual = null
    ),

    (
        get_dict(level, Expr, Expected),
        degree_order(Actual, A),
        degree_order(Expected, B)
    ->
        (
            A >= B
        ->
            Status = satisfied
        ;
            Status = violated
        )
    ;
        Status = unknown
    ),

    status_string(Status, Text),

    Result = _{
        status: Text,
        expression: Expr,
        actual: Actual
    }.


evaluate_expression(Profile, Expr, Result) :-
    is_dict(Expr),
    get_dict(kind, Expr, Kind),
    memberchk(Kind, ["min", "max", "equals", "in"]),
    !,

    (
        get_dict(field, Expr, Field),
        profile_value(Profile, Field, Actual)
    ->
        true
    ;
        Actual = null
    ),

    evaluate_atomic_expression(
        Kind, Expr, Actual, Status
    ),

    status_string(Status, Text),

    Result = _{
        status: Text,
        expression: Expr,
        actual: Actual
    }.


% Unsupported expression: never mark as satisfied.
evaluate_expression(_, Expr, Result) :-
    Result = _{
        status: "unknown",
        expression: Expr,
        actual: null
    }.


% ------------------------------------------------------------
% 8. Atomic JSON expression evaluation
% ------------------------------------------------------------

evaluate_atomic_expression(_, _, Actual, unknown) :-
    missing_value(Actual), !.


evaluate_atomic_expression("min", Expr, Actual, Status) :-
    !,
    (
        get_dict(value, Expr, Expected)
    ->
        check_requirement(
            minimum(Expected), Actual, Status
        )
    ;
        Status = unknown
    ).


evaluate_atomic_expression("max", Expr, Actual, Status) :-
    !,
    (
        get_dict(value, Expr, Expected)
    ->
        check_requirement(
            maximum(Expected), Actual, Status
        )
    ;
        Status = unknown
    ).


evaluate_atomic_expression("equals", Expr, Actual, Status) :-
    !,
    (
        get_dict(value, Expr, Expected)
    ->
        check_requirement(
            equals(Expected), Actual, Status
        )
    ;
        Status = unknown
    ).


evaluate_atomic_expression("in", Expr, Actual, Status) :-
    !,
    (
        get_dict(values, Expr, Expected)
    ->
        check_requirement(
            one_of(Expected), Actual, Status
        )
    ;
        Status = unknown
    ).
