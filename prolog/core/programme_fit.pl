:- module(programme_fit, [classify_programme_fit/5]).

% Field matching is a DSS discovery signal, never admission or scholarship
% eligibility. Direct fields and verified interdisciplinary research areas are
% independent. Absence of an area is NOT evidence of non-matching unless a
% programme's field scope has been explicitly reviewed as exhaustive.
known_field(Value) :- string(Value), Value \= "", \+ memberchk(Value,["unknown","null","not_provided"]).
valid_fields(Fields) :- is_list(Fields), forall(member(F,Fields),known_field(F)).

classify_programme_fit(Target, Direct, Cross, Exhaustive, unknown) :-
    ( \+ known_field(Target)
    ; \+ valid_fields(Direct)
    ; \+ valid_fields(Cross)
    ; \+ memberchk(Exhaustive,[true,false])
    ), !.
classify_programme_fit(Target, Direct, _, _, direct_match) :-
    memberchk(Target,Direct), !.
classify_programme_fit(Target, _, Cross, _, interdisciplinary_match) :-
    memberchk(Target,Cross), !.
classify_programme_fit(_, _, _, true, not_matched) :- !.
classify_programme_fit(_, _, _, _, unknown).
