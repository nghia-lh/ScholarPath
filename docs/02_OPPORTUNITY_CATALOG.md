# Module 1 — Opportunity Catalog (v0.2)

## Mục tiêu
Tách **chương trình nhập học** và **học bổng** thành 2 loại cơ hội. Người dùng có thể tìm chương trình kể cả khi chưa biết mình muốn tài trợ bao nhiêu phần trăm. Khi cần, scholarship liên kết với program bằng `applicable_programs`.

## Các file mới
- `backend/app/catalog_service.py`: tải JSON, kiểm tra ID, lọc theo nước/bậc học/ngành/loại, xem chi tiết, thống kê.
- `backend/tests/test_catalog.py`: 8 test mới.
- `backend/app/main.py`: thêm API tra cứu.

## Cách chạy
Từ thư mục gốc ScholarPath:

```bash
source .venv/bin/activate
python -m pytest -q
python -m uvicorn backend.app.main:app --reload
```

Mở `http://127.0.0.1:8000/docs` hoặc truy cập:

- `GET /api/opportunities`: danh sách chương trình + học bổng demo.
- `GET /api/opportunities?country=Germany`: lọc quốc gia.
- `GET /api/opportunities?opportunity_type=scholarship`: chỉ học bổng.
- `GET /api/opportunities?degree_level=master&field=artificial_intelligence`: lọc bậc học + ngành.
- `GET /api/opportunities/program/demo_ai_msc`: chi tiết một chương trình và yêu cầu.
- `GET /api/opportunities/summary`: thống kê catalog.

## Các khái niệm cần hiểu (3 phút)
- **Program**: nơi học, bậc học, yêu cầu nhập học và chi phí (không mặc định có học bổng).
- **Scholarship**: nguồn tài trợ có điều kiện riêng, gắn một hoặc nhiều program.
- **Discovery**: tìm theo quốc gia/ngành/bậc học, **không khẳng định đủ điều kiện**.
- **Eligibility**: chỉ được xét ở bước `/api/analyze` bằng rule engine; `unknown` khi thiếu dữ liệu.
- **Verification**: bộ fixture hiện đều `synthetic_demo`, `not_real`. Chưa phải dữ liệu năm 2026/2027.

## Bước tiếp theo
Chúng ta sẽ thêm chương trình IT có nguồn chính thức theo nhiều quốc gia vào catalog tách biệt, kèm `source_url`, `intake`, `verified_at`, `requirement_verification` và `application_status`. **Không được tự suy diễn GPA, IELTS, học phí hoặc deadline khi nguồn không có**. Sau đó mới nối các nguồn thật với Prolog và financial/ranking engine.
