
:- module(scholarship_rules, [
    check_requirement/3,
    combine_results/2,
    evaluate_eligibility/3
]).

% Mỗi điều kiện có ba trạng thái:
% satisfied: đáp ứng
% violated: không đáp ứng
% unknown: chưa đủ thông tin

% Kiểm tra điều kiện bằng giá trị chính xác.
check_requirement(equals(_Expected), Actual, Result) :-
    ( var(Actual) ; Actual == unknown ; Actual == null ),
    !,
    Result = unknown.

check_requirement(equals(Expected), Actual, satisfied) :-
    Actual == Expected,
    !.
check_requirement(equals(_), _, violated).

% Kiểm tra giá trị tối thiểu.
check_requirement(minimum(_), Actual, unknown) :-
    ( var(Actual) ; Actual == unknown ; Actual == null ),
    !.
check_requirement(minimum(Min), Actual, satisfied) :-
    number(Actual),
    number(Min),
    Actual >= Min,
    !.
check_requirement(minimum(Min), Actual, violated) :-
    number(Actual),
    number(Min),
    Actual < Min,
    !.
check_requirement(minimum(_), _, unknown).

% Kiểm tra một giá trị có thuộc danh sách được phép.
check_requirement(one_of(_), Actual, unknown) :-
    ( var(Actual) ; Actual == unknown ; Actual == null ),
    !.
check_requirement(one_of(Allowed), Actual, satisfied) :-
    is_list(Allowed),
    memberchk(Actual, Allowed),
    !.
check_requirement(one_of(Allowed), _, violated) :-
    is_list(Allowed),
    !.
check_requirement(one_of(_), _, unknown).

% Kết hợp kết quả theo logic AND ba giá trị.
% Có một điều kiện vi phạm => violated.
% Không vi phạm nhưng còn thiếu dữ liệu => unknown.
% Tất cả đáp ứng => satisfied.

combine_results(Results, violated) :-
    memberchk(violated, Results),
    !.
combine_results(Results, unknown) :-
    memberchk(unknown, Results),
    !.
combine_results(_, satisfied).

% Nhận một danh sách các cặp requirement-value.
% Ví dụ:
% [minimum(3.0)-3.5, equals(master)-master]

evaluate_eligibility(Checks, Status, Details) :-
    maplist(evaluate_check, Checks, Details),
    maplist(check_status, Details, Results),
    combine_results(Results, Status).

evaluate_check(Requirement-Value, result(Requirement, Status)) :-
    check_requirement(Requirement, Value, Status).

check_status(result(_, Status), Status).
