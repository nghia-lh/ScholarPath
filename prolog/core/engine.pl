:- use_module(library(http/json)).
:- use_module(library(lists)).

% JSON request -> declarative Prolog interpreter -> JSON response.
% Never execute user-supplied Prolog terms; only a fixed list of safe operators.

main :-
    json_read_dict(user_input, Input),
    get_dict(profile, Input, Profile),
    get_dict(requirements, Input, Requirements),
    maplist(check_requirement(Profile), Requirements, Checks),
    maplist(check_status, Checks, Statuses),
    overall(Statuses, Overall),
    findall(Id, (member(Check, Checks), Check.status \= "satisfied", Id=Check.id), Missing),
    Reply = _{status:Overall, checks:Checks, missing_or_failed:Missing},
    json_write_dict(current_output, Reply, [width(0)]), nl.

check_status(Check, Status) :- Status = Check.status.

check_requirement(Profile, Requirement, Result) :-
    get_dict(expr, Requirement, Expr),
    evaluate(Profile, Expr, Decision),
    Result = Decision.put(id, Requirement.id).

field_value(Profile, Field, Value) :-
    (string(Field) -> atom_string(Key, Field) ; Key = Field),
    get_dict(Key, Profile, V),
    V \== null,
    V \== @(null),
    nonvar(V),
    Value = V.

truth_min(Value, Target, "satisfied") :- number(Value), Value >= Target, !.
truth_min(_, _, "violated").
truth_max(Value, Target, "satisfied") :- number(Value), Value =< Target, !.
truth_max(_, _, "violated").

check_simple(Profile, Expr, Status, Actual) :-
    Kind = Expr.kind,
    ( Kind == "degree_at_least" ->
        ( field_value(Profile, degree_level, Actual) ->
            level_order(Actual, A), level_order(Expr.level, B),
            ( A >= B -> Status="satisfied" ; Status="violated" )
        ; Actual = null, Status="unknown" )
    ; get_dict(field, Expr, Field),
      ( field_value(Profile, Field, Actual) ->
          ( Kind == "min" -> truth_min(Actual, Expr.value, Status)
          ; Kind == "max" -> truth_max(Actual, Expr.value, Status)
          ; Kind == "equals" -> (Actual == Expr.value -> Status="satisfied" ; Status="violated")
          ; Kind == "in" -> (memberchk(Actual, Expr.values) -> Status="satisfied" ; Status="violated")
          ; throw(error(domain_error(requirement_kind, Kind),_)) )
      ; Actual = null, Status="unknown" )
    ).

level_order("high_school", 0).
level_order("bachelor", 1).
level_order("master", 2).
level_order("phd", 3).

check_child(Profile, Expr, Output) :- evaluate(Profile, Expr, Output).
child_status(Item, Status) :- Status=Item.status.

evaluate(Profile, Expr, Result) :-
    Kind = Expr.kind,
    ( memberchk(Kind, ["all","any","at_least"]) ->
        maplist(check_child(Profile), Expr.items, Children),
        maplist(child_status, Children, Statuses),
        ( Kind == "all" -> all_status(Statuses, Status)
        ; Kind == "any" -> any_status(Statuses, Status)
        ; count_status("satisfied",Statuses,Yes),
          count_status("unknown",Statuses,Unknown),
          Target=Expr.count,
          ( Yes>=Target -> Status="satisfied"
          ; Yes+Unknown<Target -> Status="violated"
          ; Status="unknown" ) ),
        Result=_{status:Status,expression:Expr,children:Children}
    ; Kind == "not" ->
        evaluate(Profile, Expr.item, Child),
        flipped(Child.status, Status),
        Result=_{status:Status,expression:Expr,children:[Child]}
    ; check_simple(Profile, Expr, Status, Actual),
      Result=_{status:Status,expression:Expr,actual:Actual}
    ).

count_status(Wanted, Items, Count) :- include(=(Wanted), Items, Filtered), length(Filtered, Count).
overall([], "unknown") :- !.
overall(Statuses, "ineligible") :-
    memberchk("violated", Statuses), !.
overall(Statuses, "unknown") :-
    memberchk("unknown", Statuses), !.
overall(_, "eligible").
% For composite all() we use raw expression statuses, not eligibility strings.
all_status([], "unknown") :- !.
all_status(Statuses, "violated") :-
    memberchk("violated", Statuses), !.
all_status(Statuses, "unknown") :-
    memberchk("unknown", Statuses), !.
all_status(_, "satisfied").

any_status([], "unknown") :- !.
any_status(Statuses, "satisfied") :-
    memberchk("satisfied", Statuses), !.
any_status(Statuses, "unknown") :-
    memberchk("unknown", Statuses), !.
any_status(_, "violated").

flipped("satisfied","violated").
flipped("violated","satisfied").
flipped("unknown","unknown").
