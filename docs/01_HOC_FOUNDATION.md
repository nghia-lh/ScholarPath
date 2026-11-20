# ScholarPath — Học Foundation cùng nhau

Tài liệu hướng dẫn học code theo từng bước, **không phải đề cương**.

## Mục tiêu buổi đầu

Sau khi đọc và chạy foundation, bạn phải giải thích được:

1. Một hồ sơ sinh viên được biểu diễn ra sao?
2. Một chương trình và điều kiện đầu vào được biểu diễn ra sao?
3. Prolog xác định `satisfied`, `violated`, `unknown` như thế nào?
4. Khác nhau giữa `eligible` và `awarded`?
5. Why `What-if` không được ghi đè hồ sơ?
6. API nhận input và trả output thế nào?

## Sơ đồ luồng

```text
Client gửi JSON profile
          |
          v
FastAPI: validate dữ liệu (models.py)
          |
          v
Catalog fixture (data/catalog.json)
          |
          v
Prolog bridge -> SWI-Prolog (nếu đã cài)
               -> Python reference fallback (nếu thiếu SWI-Prolog)
          |
          v
Eligibility results + reasons
          |
          v
Basic scoring + cost (minh họa)
          |
          v
JSON response
```

## Bài học 1 — Dữ liệu khác luật

Mở `data/catalog.json`:
- `programs`: những chương trình mẫu, có `requirements` riêng.
- `scholarships`: nguồn tài trợ mẫu, có `requirements` và `applicable_programs`.
- `requirements`: mỗi điều kiện có ID và biểu thức (`expr`).

Ví dụ:

```json
{"id":"gpa","expr":{"kind":"min","field":"gpa","value":3.0}}
```

Nghĩa là yêu cầu GPA ≥ 3.0. **Đây là ngưỡng giả lập**, không phải điều kiện của trường thật.

Một phép `any` tương đương OR: chỉ cần một trong IELTS/TOEFL thỏa. Nếu IELTS không đủ nhưng TOEFL chưa khai, kết quả `unknown`, không phải `violated`.

**Bạn thử:** tìm trong catalog chỗ dùng `any` và giải thích bằng lời.

## Bài học 2 — Kiểm tra hồ sơ

Mở `backend/app/models.py`. `Profile` định nghĩa trường nào được phép nhập, ví dụ `gpa` trong [0, 4], `ielts` trong [0, 9]. Nếu người dùng nhập IELTS 20, API trả lỗi 422.

**Bạn thử:** gọi `/api/analyze` với `ielts: 20`, xem thông báo lỗi.

## Bài học 3 — Logic ba trạng thái

Mở `prolog/core/engine.pl` và `backend/app/engine.py`.

- `satisfied`: có dữ liệu và thỏa điều kiện.
- `violated`: có dữ liệu, điều kiện không thỏa.
- `unknown`: thiếu dữ liệu cần thiết.

Quy tắc AND (`all`): một `violated` -> `violated`; nếu không có `violated` nhưng có `unknown` -> `unknown`.

Quy tắc OR (`any`): một `satisfied` -> `satisfied`; nếu không có `satisfied` nhưng có `unknown` -> `unknown`.

**Bạn thử:** profile IELTS 7.0, TOEFL không có; điều kiện IELTS ≥ 7.5 OR TOEFL ≥ 90. Vì sao kết quả là `unknown`?

## Bài học 4 — API dùng Prolog thế nào?

Mở `backend/app/prolog_bridge.py`:
- Python tạo JSON chứa profile + requirements.
- Gọi `swipl` bằng subprocess với tên script cố định.
- Prolog đọc JSON, diễn giải toán tử whitelist và trả JSON.
- Python nhận JSON và đưa vào response.

Không đưa câu lệnh Prolog do người dùng nhập vào `subprocess` để thực thi tùy ý.

**Bạn thử:** cài SWI-Prolog, gọi `/api/health` và kiểm tra có `prolog_available: true`; gọi analyze và tìm `reasoning_engine: "swi_prolog"` trong `checks` của admission.

## Bài học 5 — What-if

Mở `backend/app/main.py`.
- Phân tích hồ sơ gốc -> danh sách A.
- Sao chép hồ sơ + thay đổi (`changes`) -> danh sách B.
- So sánh trạng thái để đưa ra `differences`.
- Hồ sơ gốc vẫn giữ nguyên.

**Bạn thử:** IELTS 7.0 -> 7.5; quan sát chương trình Demo MSc Computer Science.

## Bài học 6 — Test

```bash
python -m pytest -q
```

Test quan trọng: Không có IELTS -> `unknown`; GPA cao không thể bù cho thiếu bằng cấp; nationality không được mặc định là điều kiện của mọi học bổng; What-if không ghi đè hồ sơ.

## Những thứ chưa làm (cố ý)

1. **Opportunity Catalog thật:** tìm nhiều quốc gia, nhập nguồn, intake, deadline và trạng thái xác minh.
2. **Prolog chuyên sâu:** ngoại lệ, điều kiện theo thời gian, bằng cấp tương đương, proof trace nâng cao, funding constraints.
3. **DSS ranking thực:** QS/THE theo nguồn/năm, trọng số, normalization, fairness, sensitivity.
4. **Frontend React:** form, bảng chương trình, compare, timeline.
5. **NLP/NLU + LLM:** phân tích intent/entity thành JSON schema; backend kiểm tra trước khi gọi Prolog.
6. **RAG:** retriever nguồn chính thức, provenance và review trước khi đưa thành facts.
7. **Research matching / portfolio optimization / visa readiness**.

## Bước tiếp theo cùng nhau

**Bài 2: Opportunity Catalog thật.** Lấy 3 trường hợp có nguồn rõ (một admission, một university scholarship, một government scholarship) để thiết kế `source`, `intake`, `requirements`, `verification_status`. Không tự điền các ngưỡng không được công bố.
