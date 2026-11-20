# ScholarPath — Foundation v0.1

**Mục tiêu:** Xây nền tảng đủ nhỏ để học từng phần, trước khi triển khai đầy đủ ScholarPath.

**Hiện đã có:** Catalog minh họa (không phải học bổng thật), model hồ sơ, rule evaluator, SWI-Prolog bridge, API analyze/what-if, test.

**Chưa có:** Cơ sở dữ liệu chương trình thật, frontend, PostgreSQL, LLM/NLP, RAG, ranking có dữ liệu QS/THE, professor matching, funding-combination.

> Tất cả tên trường, học bổng, mức học phí, yêu cầu và điểm số trong `data/catalog.json` là **DỮ LIỆU GIẢ LẬP** để kiểm thử. Không dùng để tư vấn tuyển sinh thật.

## 1. Chuẩn bị

- Python 3.11+ (khuyến nghị 3.12/3.13)
- SWI-Prolog (khuyến nghị; nếu không cài được thì API chạy bằng **Python reference fallback**, ghi rõ trong kết quả)

Kiểm tra:

```bash
python --version
swipl --version
```

## 2. Chạy API

Từ thư mục `ScholarPath`:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows PowerShell: .venv\\Scripts\\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --reload
```

Truy cập `http://127.0.0.1:8000/docs` để thử API theo giao diện Swagger.

Kiểm tra `GET /api/health` để xem `prolog_available`. Nếu `false`, hệ thống sẽ dùng Python evaluator để kiểm thử; **không được coi đó là bằng chứng đã chạy được Prolog**.

## 3. Thử phân tích hồ sơ

Trong Swagger, chọn `POST /api/analyze` và dùng JSON sau:

```json
{
  "profile": {
    "nationality": "Vietnam",
    "degree_level": "bachelor",
    "degree_field": "computer_science",
    "gpa": 3.5,
    "ielts": 7.0,
    "research_years": 0,
    "budget_usd": 30000,
    "target_level": "master"
  }
}
```

Sau đó thử thêm `"changes": {"ielts": 7.5}` tại cấp ngoài `profile` để so sánh What-if. Hồ sơ gốc không bị cập nhật.

## 4. Chạy test

```bash
python -m pytest -q
```

## 5. Thứ tự học code

1. `data/catalog.json` — dữ liệu và điều kiện biểu diễn bằng JSON.
2. `backend/app/models.py` — schema và kiểm tra dữ liệu nhập.
3. `backend/app/engine.py` — logic 3 trạng thái & financial/ranking demo (bản tham chiếu Python).
4. `prolog/core/engine.pl` — cùng kiểu suy luận bằng Prolog.
5. `backend/app/prolog_bridge.py` — kết nối Python -> SWI-Prolog bằng JSON.
6. `backend/app/main.py` — API.
7. `backend/tests/test_engine.py` — test kiểm chứng.

Đọc `docs/01_HOC_FOUNDATION.md` để học từng bước và biết chính xác phần tiếp theo sẽ làm.

## 6. Lưu ý an toàn diễn giải

- `eligible` hiện chỉ có nghĩa là *đã thỏa mọi điều kiện có trong fixture*; chưa chứng minh đủ điều kiện nhập học ngoài đời.
- `unknown` là thông tin thiếu, không phải bị từ chối.
- Kết quả học bổng `eligible` chỉ nghĩa là đủ điều kiện sơ bộ, **không phải đã được trao học bổng**.
- Đánh giá tài chính/ranking trong foundation dùng giá trị giả lập. Đừng xem như tư vấn thực tế.

## Module 1 — Opportunity Catalog (v0.2)

Đã thêm API tra cứu chương trình và học bổng theo nước/bậc học/ngành/loại; xem `docs/02_OPPORTUNITY_CATALOG.md`.

- `GET /api/opportunities`
- `GET /api/opportunities/summary`
- `GET /api/opportunities/{opportunity_type}/{opportunity_id}`

**Lưu ý:** Tất cả dữ liệu vẫn là demo. Các API tìm kiếm không đồng nghĩa đã xác minh eligibility hay đợt tuyển sinh hiện tại.
