# ScholarPath v0.2 — Roadmap hoàn thành dự án (cập nhật 08/12/2026)

## 0. Mốc chuẩn và cách hiểu tiến độ

Mốc chuẩn: source `ScholarPath_CURRENT_FULL.zip` cộng bản 1C.4d.39 đã cài và kiểm thử trên máy người phát triển. **Không đồng nhất `tests passed` với mức độ hoàn thành sản phẩm.** Đối với các bản 1C.4d.38 hoặc thay đổi cá nhân chưa nằm trong snapshot, luôn so sánh/merge trước khi ghi đè dữ liệu.

| Hạng mục đo được | Hiện tại | Đích nghiệm thu |
| --- | ---: | ---: |
| Scholarship records | 54/54 | 54 bản ghi thật, ID ổn định |
| Scholarship review records | 54/54 | 54 bản review đầy đủ theo kỳ |
| Staged requirement trees | 18/54 trong source snapshot | 54 cây **đầy đủ**, không chỉ một nhánh |
| Không có staged tree | 36/54 trong source snapshot | 0 |
| Eligibility tự động hoàn chỉnh / đã phát hành | 0/54 | 54/54, chỉ khi qua Evidence Gate |
| Funding records có `funding_details` | 18/54 sau 1C.4d.42 | 54/54 có cấu trúc và căn cứ/unknown rõ ràng |
| Verified programme records | 1 | Tăng theo mục tiêu nước/ngành/bậc học; không bịa số lượng |
| Official source registry | 62 sau 1C.4d.43 (thêm nguồn trường Caldwell) | Nguồn đủ bao phủ các kỳ/chính sách của từng record |
| Official scholarship website link | 54/54 đã liên kết đến nguồn chính thức trong registry | 54/54 URLs được kiểm tra tồn tại/đúng học bổng và kỳ; trang chung được ghi rõ |
| Backend regression | 654 passed trên Mac sau 1C.4d.41; bản 42 chờ xác nhận | Green + kiểm thử end-to-end |

Các con số 18/36 là từ snapshot đã kiểm tra, không khẳng định trạng thái của mọi patch chưa được cài. **`unknown` không phải `ineligible`; hết hạn nộp không làm một ứng viên lịch sử thành `ineligible`.**

## 1. Hướng kỹ thuật KHÔNG thay đổi

`Nguồn chính thức -> Requirement/Funding KB -> Student Profile -> SWI-Prolog -> Per-criterion status + explanation -> DSS/Frontend`.

- **Chỉ SWI-Prolog quyết định** admission/scholarship eligibility, khả năng kết hợp funding khi dựa trên luật, và trạng thái điều kiện; Python chỉ nạp, chuẩn hóa dữ kiện, điều phối, xử lý phép tính tài chính và hiển thị.
- Requirement tree phải biểu diễn `AND/OR/NOT/conditional`, `not_applicable`, exceptions, lịch sử theo cycle, programme, nationality và `unknown`.
- Phân biệt điều kiện bắt buộc, yếu tố cạnh tranh, hồ sơ/application, điều kiện duy trì sau nhận; scholarship/admission/visa/funding không bị gộp thành một kết luận.
- Không tự chuyển GPA 4/7/10/100, không suy đoán ngưỡng; phải có phương pháp quy đổi hợp lệ cho đúng trường, cycle và học bạ.

## 2. Roadmap theo thứ tự ưu tiên, có cổng nghiệm thu (gates)

### Gate A — Kiểm kê và khóa dữ liệu gốc [CẦN DUY TRÌ]

- [x] Có 54 scholarship IDs và review tương ứng; 61 nguồn đã được lưu.
- [ ] Chốt chính xác bản nguồn trên máy sau mọi patch; đối chiếu `source_ids`, review, funding và staged leaves, phát hiện trùng/obsolete; **không nghiên cứu lại mục đã được xác minh đúng**.
- [ ] Mỗi khi phát hiện một loại điều kiện mới, rà soát **54/54 học bổng**, gắn `applicable / verified_not_applicable / unresolved` có bằng chứng.

**Nghiệm thu:** 54 ID không thiếu/trùng; không dùng trạng thái `verified_not_applicable` do chỉ vắng dữ liệu.

### Gate B — Hoàn thiện 54 bộ tiêu chí chính thức [ƯU TIÊN 1 — CHƯA ĐẠT]

- [ ] Với **từng học bổng theo kỳ tuyển sinh**, kiểm đủ nationality/citizenship/residence, tuổi, target degree, admission/programme/field, GPA tổng/major/course/WAM, grade conversion, ngoại ngữ (IELTS/TOEFL/HSK/JLPT...), test GRE/GMAT/SAT, work/research, papers, supervisor, tài liệu, recommendations, pathway, hạn nộp, loại trừ, ngoại lệ, funding combination, conditions after award.
- [ ] Phân biệt `hard`, `conditional`, `competitive`, `post_award`, `unknown`; lưu URL/trích đoạn/timestamp/source ownership và scope (cycle, track, course, programme).
- [ ] Làm hết phần còn thiếu của **18 trees hiện có**, rồi phần **36 chưa có tree**; ưu tiên nhóm thiếu hơn là làm lại Griffith/DAAD/NUS nếu chứng cứ cũ đủ.

**Nghiệm thu:** 54/54 đã xác minh đầy đủ các nhánh có áp dụng; không có compulsory requirement chưa được đối chiếu. Các trường hợp thiếu nguồn không được đánh dấu complete.

### Gate C — SWI-Prolog suy luận đủ cả 54 [ƯU TIÊN 1 — CHƯA ĐẠT]

- [x] SWI-Prolog core, Evidence Gate, conditional tree, staged preview, profile-to-Prolog API đã hiện diện.
- [ ] Chuyển toàn bộ hard requirements và exceptions đã verified thành **complete requirement trees**, không chỉ staged leaves.
- [ ] Cho từng scholarship: kiểm `satisfied / violated / unknown / not_applicable`, các nhánh `AND/OR/NOT`, requirements theo programme/route/cycle, giải thích nguồn của từng kết quả.
- [ ] Chỉ phát hành eligibility khi **toàn bộ** compulsory requirements được kiểm chứng; bảo toàn historical eligibility ngay cả khi application closed.

**Nghiệm thu:** 54/54 bộ yêu cầu dùng được bằng SWI-Prolog thật, có counterexample tests; không có Python/LLM fallback quyết định eligibility.

### Gate D — Funding policies và tài chính [ƯU TIÊN 1, LÀM SONG SONG B/C]

- [x] 18/54 học bổng đã có `funding_details` (sau 1C.4d.42); KHÔNG đồng nghĩa toàn bộ terms hoàn tất. Validator xuất audit trạng thái cho tất cả 54 ID.
- [ ] Bổ sung **36 học bổng chưa có funding cấu trúc**, từng scholarship/cycle: full cost vs 100% tuition vs partial %, fixed amount, stipend theo tháng/năm, tiền tệ, thời hạn, bảo hiểm, vé máy bay, eligibility của khoản tài trợ, điều kiện gia hạn, caps và combinations.
- [ ] Hoàn thiện tính tổng học phí/sinh hoạt/chi phí khác *cho đúng kỳ và số năm*, phần học bổng chi trả và ngân sách còn thiếu; không tính chồng khoản.
- [ ] Phân biệt chính sách chưa xác minh (`unknown`) với bằng chứng rằng một khoản không được tài trợ.

**Nghiệm thu:** 54/54 funding policies có cấu trúc, nguồn và trạng thái rõ ràng; tính tài chính không dùng số tiền suy đoán. Full tuition **không** bị gán fully funded.

### Gate E — Student Profile, progressive follow-up và UI [ƯU TIÊN 2]

- [x] Có form profile, GPA/subject/course, experience normalizer, APIs Prolog và follow-up nền tảng.
- [ ] Sau vòng sàng lọc, chỉ yêu cầu GPA môn, chứng chỉ, documents/research/experience khi **học bổng cụ thể** có requirement cần và profile chưa cung cấp; không hỏi thêm nếu bị loại chắc chắn bởi hard rule.
- [ ] Kết nối frontend với API và explanation cạnh từng scholarship, không thay bố cục thiết kế hiện tại; phân biệt `eligible`, `ineligible`, `conditional`, `unknown`, `needs_input`.
- [ ] Lưu trữ profile phù hợp và thử What-if mà không ghi đè profile gốc.

**Nghiệm thu:** End-to-end profile → 54 candidates → follow-up đúng mục tiêu → SWI-Prolog rerun → explanation và funding/remaining-cost hiển thị đúng.

### Gate F — Programme Discovery + các DSS module [ƯU TIÊN 2]

- [ ] Mở rộng chương trình thật (hiện verified programmes = 1), có self-funded paths, đúng nguồn và kỳ.
- [ ] Admission eligibility độc lập với scholarship và funding; reverse matching tất cả cơ hội phù hợp.
- [ ] Ranking theo tài chính, học thuật, balanced; MCDA có trọng số đổi được, sensitivity; không dùng dữ liệu QS/THE hoặc professor rank bịa đặt.
- [ ] What-if, multi-step pathways, funding combinations, readiness/admission/visa, source/fraud checks và application portfolio optimization.
- [ ] Professor/lab matching cho research: lab fit, supervisor recruiting và nguồn funding có bằng chứng.

**Nghiệm thu:** Ít nhất một bài test end-to-end cho từng module có dữ liệu thật hoặc gắn nhãn demo rõ ràng; các kết quả xếp hạng và tài chính giải thích được.

### Gate G — Ask ScholarPath + RAG [ƯU TIÊN 3]

- [ ] NL parser chuyển câu hỏi thành intent + structured profile / what-if / catalogue query; form và Ask dùng cùng một Prolog core.
- [ ] RAG truy xuất nguồn chính thức và đoạn bằng chứng, có provenance, phân biệt cycle; không tự sáng tác luật hoặc quyết định eligibility.
- [ ] Kiểm thử prompt ambiguity, nguồn lỗi thời và hallucination.

**Nghiệm thu:** Câu hỏi tự nhiên và form trên cùng hồ sơ cho kết quả Prolog nhất quán; mọi luật đều truy ra nguồn gốc.

### Gate H — Nghiệm thu toàn bộ [CUỐI DỰ ÁN]

- [ ] Backend tests + SWI-Prolog integration, frontend build/browser tests và end-to-end flows; kiểm tất cả nhánh cần thiết của 54 scholarship trees.
- [ ] Kiểm 54/54 eligibility + 54/54 funding; kiểm tra các historical cycles, exclusions, course-specific requirements, không có nguồn giả và không có release thiếu bằng chứng.
- [ ] Đồng bộ README/docs với sản phẩm; xác định và xóa/hợp nhất script/report/test trùng **sau khi** kiểm phụ thuộc; không xóa dữ liệu chính.
- [ ] Demo được: form -> Prolog giải thích -> bổ sung hồ sơ -> học bổng + funding -> ranking/what-if, Ask + RAG theo phạm vi.

**Nghiệm thu:** Sản phẩm DSS dùng được từ đầu đến cuối, số liệu và nguồn truy vết được, không nhầm staged preview với eligibility toàn phần.

## 3. Phạm vi 17 chức năng gốc và nơi nghiệm thu

| Chức năng | Gate |
| --- | --- |
| 01 Student Profile | E |
| 02 Programme Discovery, self-funded | F |
| 03 Reverse Scholarship Matching | B, C, F |
| 04 Prolog admission/scholarship/funding/document readiness | B, C, F |
| 05 Scholarship & University Ranking | D, F |
| 06 Financial Feasibility | D |
| 07 Professor/Lab Matching | F |
| 08 What-if/Counterfactual | E, F |
| 09 Multi-step Path Planning | F |
| 10 Funding Combination | D, F |
| 11 Admission & Visa Readiness | F |
| 12 Decision Sensitivity | F |
| 13 Source/Fraud Verification | A, B, F |
| 14 Portfolio Optimization | F |
| 15 Ask ScholarPath NLU | G |
| 16 RAG/Evidence Retrieval | G |
| 17 Explanation/Comparison Dashboard | C, E |

## 4. Thứ tự triển khai thực tế từ sau 1C.4d.39

1. **Ngay sau mốc 39:** Giữ nguyên source chạy 651 tests; bảo vệ chống test khóa cứng `funding_details == 7` khi thêm các học bổng tiếp theo; không xây thêm engine.
2. **Các đợt kế:** Dùng review/source hiện có xử lý lần lượt scholarship chưa có tree và các thiếu sót quan trọng của tree cũ, kèm funding vào *cùng record*; mỗi đợt kiểm toàn catalog để không bỏ sót/đụng những cái đã làm.
3. **Khi một học bổng thực sự hoàn chỉnh:** Mới bật eligibility tự động **cho chính học bổng đó** qua Evidence Gate; SWI-Prolog trả đầy đủ explanation; không cần chờ 54/54 mới được thử luồng end-to-end.
4. **Sau dữ liệu và Prolog ổn:** Nối frontend progressive inputs, funding calculator, discovery/ranking và các module DSS.
5. **Cuối cùng:** Ask + RAG, kiểm toàn diện, dọn file thừa, cập nhật README và demo.

## 5. Cách đo tiến độ trong các lượt tiếp theo

Mỗi bản cập nhật chỉ báo cáo **5 con số có ý nghĩa**: `(1) eligibility hoàn chỉnh/54; (2) staged nhưng chưa hoàn chỉnh/54; (3) chưa có tree/54; (4) funding verified/54; (5) regressions pass/fail`. Ghi kèm IDs đã thực sự hoàn chỉnh hoặc các điều kiện còn thiếu. Không tự tạo báo cáo JSON theo phiên bản và không tăng số tests chỉ để đẹp thống kê.

**Cam kết chất lượng:** không thể đảm bảo “không thiếu bất cứ điều kiện nào” khi nguồn chính thức không công bố đầy đủ; trường hợp đó phải có `unknown` và unresolved reason, không suy đoán, không phát hành eligibility.

## Tiến độ sau 1C.4d.42 (funding, kiểm kê 54/54)

- Tất cả **54 scholarship ID** được liệt kê trong `funding_coverage.status_by_scholarship` của `python3 -m backend.app.knowledge_base_validator`. Đây là **kiểm kê cấu trúc catalog**, không phải khẳng định đã đọc và xác minh hết chính sách chính thức của 54 học bổng.
- **18** có ít nhất một thành phần funding có nguồn và scope (`documented_components_not_exhaustive`). **36** còn thiếu cấu trúc tài trợ (`unresolved_no_structured_terms`). **0** có signoff kiểm đủ mọi khoản funding. Không ghi `verified_not_applicable` khi chưa có bằng chứng.
- Bổ sung từ trang chính thức: JASSO Honors (stipend JPY 48.000/30.000 theo loại trường, 6/12 tháng), Oxford Clarendon (toàn bộ course fees, living grant theo route, không mặc định GBP 20.780 của 2025/26 cho năm 2027), Oxford Reach (course fees, living grant chưa công bố số, một vé khứ hồi/năm), UQ International Excellence (giảm 25% tuition cho kỳ 2027).
- B/C chưa thay đổi: 18 staged trees trong source, 0 eligibility toàn phần; không tự phát hành eligibility chỉ vì funding có dữ liệu.
- Đợt tiếp theo phải tiếp tục **cùng nhóm funding trên 36 học bổng unresolved** và rà lại 18 chính sách một cách đầy đủ trước khi đánh dấu Gate D xong.

## 4. Bản 1C.4d.43 — Official Scholarship Website (Gate A + E)

- [x] Toàn bộ 54 record có `official_scholarship_url`, `official_scholarship_source_id`, `official_link_scope`; validator đối chiếu HTTPS, quyền sở hữu nguồn và URL trong registry.
- [x] Link bên ngoài ở card và panel chi tiết, trong khi nút View Details vẫn mở panel nội bộ.
- [x] Caldwell sử dụng trang chính thức của trường thay vì danh bạ EducationUSA.
- [ ] Rà soát trực tiếp trạng thái truy cập và mức độ đúng chính sách theo kỳ tuyển của **từng URL**; dữ liệu registry không tự chứng minh link đang hoạt động vào mọi thời điểm.
- [ ] Tích hợp và kiểm thử frontend build/browser trên máy có dependencies.
- [ ] Funding 18/54 và eligibility 0/54 vẫn chưa hoàn chỉnh; không suy ra eligibility từ website link.

Trường `official_link_scope=official_scheme_or_programme_page` dùng khi trang chính thức là trang tổng quan chương trình/diện học bổng, không giả là trang học bổng cá biệt.
