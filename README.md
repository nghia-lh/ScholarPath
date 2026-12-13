# ScholarPath v0.2

**Hệ hỗ trợ ra quyết định dựa trên luật cho việc lựa chọn chương trình du học và học bổng quốc tế.**

ScholarPath giúp sinh viên tìm kiếm học bổng và chương trình đào tạo phù hợp, đánh giá các điều kiện đã được xác minh, xác định thông tin còn thiếu, so sánh phương án và mô phỏng các kịch bản học thuật, tài chính. Đây là đồ án môn Hệ hỗ trợ ra quyết định (Decision Support Systems – DSS), sử dụng SWI-Prolog làm bộ máy suy luận trung tâm.

## 1. Chức năng chính

| Chức năng | Mô tả |
| --- | --- |
| Hồ sơ sinh viên (Student Profile) | Nhập quốc tịch, bậc học, ngành học, GPA, chứng chỉ ngoại ngữ, kinh nghiệm nghiên cứu, công bố khoa học, quốc gia mong muốn và ngân sách hằng năm. |
| Tìm kiếm học bổng (Scholarship Discovery) | Lọc theo hồ sơ, xem trang học bổng chính thức, bổ sung dữ kiện còn thiếu và giải thích kết quả suy luận. |
| Đánh giá điều kiện (Eligibility Reasoning) | Sử dụng SWI-Prolog để đối chiếu dữ kiện với các luật đã xác minh. |
| Tìm kiếm chương trình học (Programme Discovery) | Đánh giá mức độ phù hợp ngành học, các điều kiện tuyển sinh đã được rà soát và phương án tự túc. |
| Academic / Admission Readiness | Đối chiếu các thành phần GPA, bằng cấp, ngoại ngữ và hồ sơ nghiên cứu trong phạm vi luật có nguồn; không thay thế quyết định tuyển sinh. |
| Financial Feasibility | Ước lượng chi phí và khoản thiếu hụt theo ngân sách, đơn vị tiền tệ và kỳ tính chi phí. |
| Funding Combination | Phân bổ tài trợ theo hạng mục chi phí và quy tắc kết hợp đã rà soát; phân biệt tài trợ đã nhận do người dùng khai báo với kịch bản giả định. |
| Hỗ trợ ra quyết định (Decision Support) | So sánh, xếp hạng đa tiêu chí, phân tích độ nhạy và xác định tập phương án Pareto. |
| Application Portfolio | Lựa chọn danh mục học bổng trong phạm vi MVP theo ngân sách phí nộp hồ sơ và trạng thái điều kiện; không dự báo xác suất trúng tuyển. |
| Phân tích What-if | Mô phỏng thay đổi hồ sơ mà không ghi đè hồ sơ gốc. |
| Giao diện tương tác | Ảnh trường đại học, lưu học bổng, tiến độ đáp ứng điều kiện, nhập bổ sung trực tiếp, đánh giá lại và hồ sơ demo giả định. |
| Truy xuất bằng chứng | Hiển thị nguồn chính thức, phạm vi chính sách và điều kiện theo kỳ xét học bổng. |

## 2. Kiến trúc hệ thống

```mermaid
flowchart LR
    U[Sinh viên] --> F[Giao diện React / TypeScript]
    F --> A[FastAPI Backend]
    A --> B[Kiểm tra và xử lý hồ sơ]
    B --> P[Bộ máy suy luận SWI-Prolog]
    K[(Cơ sở tri thức và bằng chứng chính thức)] --> B
    B --> D[Phân tích tài chính và so sánh đa tiêu chí]
    P --> A
    D --> A
    A --> F
```

### Vai trò của SWI-Prolog

SWI-Prolog là bộ máy suy luận có thẩm quyền đối với các chính sách học bổng đã được phát hành trong phạm vi MVP và các điều kiện tuyển sinh dựa trên luật đã được rà soát.

- **Facts (sự kiện):** các dữ kiện về sinh viên và chính sách đã được ghi nhận.
- **Rules (luật):** điều kiện và ngoại lệ được xây dựng dựa trên nguồn đã xác minh.
- **Inference (suy luận):** đối chiếu dữ kiện với luật để xác định kết quả và giải thích điều kiện đạt, không đạt hoặc chưa đủ dữ kiện. Cây luật hỗ trợ AND, OR, NOT, AT_LEAST và CONDITIONAL. Trường hợp ngoài phạm vi đánh giá hoặc lỗi thực thi được phân biệt với trạng thái chưa đủ dữ kiện.

Python kiểm tra đầu vào, chuẩn bị dữ kiện, gọi Prolog, xử lý bằng chứng và thực hiện các phép tính hỗ trợ quyết định. Frontend thu thập thông tin và hiển thị kết quả, không tự quyết định eligibility. Các bộ đánh giá demo hoặc tham khảo cũ không được sử dụng thay thế kết luận SWI-Prolog đã xác minh.

### Công nghệ sử dụng

| Thành phần | Công nghệ |
| --- | --- |
| Frontend | React, TypeScript, CSS, Vite |
| Backend API | Python, FastAPI, Pydantic, Uvicorn |
| Bộ máy suy luận | SWI-Prolog |
| Cơ sở tri thức | Dữ kiện JSON, điều kiện chính sách và metadata nguồn |
| Kiểm thử | pytest, Node test runner, Playwright |

## 3. Phạm vi MVP

Phiên bản hiện tại gồm **10 chính sách học bổng đã phát hành chức năng đánh giá điều kiện ban đầu**, trong danh mục lớn hơn gồm 54 bản ghi học bổng, 9 bản ghi chương trình học và 135 bản ghi nguồn. Mười chính sách MVP có tổng cộng 112 lá luật nguyên tử, bao gồm các nhánh thay thế và điều kiện phạm vi. Trong 44 bản ghi học bổng còn lại, 5 chính sách có phạm vi đánh giá giới hạn và 39 bản ghi dùng để tham khảo; không tương đương với 10 chính sách MVP.

| Nhóm MVP | Tên học bổng |
| --- | --- |
| Đại học | Monash International Merit Scholarship |
| Đại học | Griffith Vice Chancellor’s International Scholarship |
| Đại học | UNSW International Student Award |
| Đại học | Deakin International Scholarship for Excellence |
| Thạc sĩ coursework | UNSW International Scientia Coursework Scholarship |
| Thạc sĩ coursework | Griffith International Academic Merit Scholarship |
| Thạc sĩ coursework | University of Bristol Think Big Scholarships |
| Thạc sĩ coursework | Maastricht University NL-High Potential Scholarship |
| Sau đại học nghiên cứu | Griffith University International Postgraduate Research Scholarship (GUIPRS) |
| Sau đại học nghiên cứu | Griffith University Postgraduate Research Scholarship (GUPRS) |

Việc phân nhóm trên mô tả cách lựa chọn chính sách cho MVP, không phải giới hạn bậc học độc quyền của từng học bổng. Một số học bổng áp dụng cho nhiều bậc học. Kết quả chỉ có hiệu lực trong phạm vi điều kiện và kỳ xét đã được rà soát; không phải mọi điều kiện tuyển sinh và điều khoản tài trợ trong danh mục đều được tự động hóa.

## 4. Cấu trúc thư mục

```text
ScholarPath/
├── backend/              # API, xử lý dữ liệu, dịch vụ và kiểm thử Python
│   ├── app/
│   ├── tests/
│   └── requirements.txt
├── frontend/             # Ứng dụng React / TypeScript
│   ├── src/
│   ├── public/           # Tài nguyên tĩnh và thông tin bản quyền ảnh
│   ├── scripts/          # Tải và kiểm tra ảnh trường
│   ├── tests/
│   ├── package.json
│   └── package-lock.json
├── prolog/core/          # Các luật suy luận SWI-Prolog
├── data/                 # Cơ sở tri thức và bằng chứng đã rà soát
│   ├── verified/
│   └── review/
├── reports/
│   └── requirement_reviews.json  # Bằng chứng chính sách cần thiết
├── scripts/              # Công cụ audit và nghiệm thu
├── docs/                 # Tài liệu phát triển được lưu giữ
├── pytest.ini
└── README.md
```

## 5. Cài đặt và khởi chạy

### Yêu cầu môi trường

- Python 3.12 (khuyến nghị).
- SWI-Prolog có trong `PATH`.
- Node.js 24 LTS (khuyến nghị) và npm tương thích với phiên bản Vite của dự án.
- Git.

Trên macOS, có thể cài SWI-Prolog bằng Homebrew:

```bash
brew install swi-prolog
swipl --version
python3 --version
node --version
npm --version
```

### Bước 1: Tải mã nguồn

```bash
git clone https://github.com/nghia-lh/ScholarPath.git
cd ScholarPath
```

Nếu repository ở chế độ Private, cần đăng nhập GitHub bằng tài khoản có quyền truy cập.

### Bước 2: Cài thư viện backend

Chạy tại thư mục gốc của dự án:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
```

### Bước 3: Khởi chạy backend

```bash
source .venv/bin/activate
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

- Tài liệu API: <http://127.0.0.1:8000/docs>
- Kiểm tra trạng thái: <http://127.0.0.1:8000/api/health>

Kết quả health cần có `prolog_available: true`. Tuy nhiên, health không chứng minh từng phép đánh giá đã sử dụng SWI-Prolog; cần xem kết quả đánh giá và báo cáo nghiệm thu. Nhãn dữ liệu cũ trong health không phải kết quả audit danh mục đã xác minh.

### Bước 4: Khởi chạy frontend

Giữ backend hoạt động và mở Terminal thứ hai tại thư mục gốc:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Truy cập <http://127.0.0.1:5173/>. Nếu cổng 5173 đang được sử dụng, chọn cổng khác còn trống và cập nhật URL khi chạy kiểm thử trình duyệt.

### Bước 5: Tải ảnh trường đại học (tùy chọn)

Chạy tại thư mục gốc:

```bash
.venv/bin/python frontend/scripts/fetch-campus-photos.py
.venv/bin/python frontend/scripts/check-campus-photos.py
```

Ảnh campus được tải về máy từ các nguồn trong manifest. Nếu không tải được ảnh (ví dụ HTTP 429), giao diện sẽ hiển thị tên trường thay thế. Thông tin tác giả và giấy phép được ghi tại `frontend/public/campus/manifest.json` và `frontend/public/campus/credits.txt`. Các ảnh tải về là tài nguyên cục bộ tùy chọn.

## 6. Hướng dẫn sử dụng

1. Vào **My Profile**, nhập hồ sơ học thuật, bậc học và quốc gia mong muốn. Để trống thông tin chưa biết thay vì đoán.
2. Bấm **Analyze My Profile** để chạy suy luận dựa trên luật.
3. Vào **Explore Scholarships**, chọn học bổng liên quan và xem tab **Eligibility**.
4. Bổ sung dữ kiện còn thiếu tại ô nhập được hướng dẫn hoặc mục hồ sơ tương ứng, rồi bấm **Re-evaluate with Prolog**.
5. Khám phá các chương trình học và xem các thành phần Admission Readiness được hỗ trợ.
6. So sánh phương án theo ưu tiên học thuật và tài chính, phân tích độ nhạy và thử kịch bản What-if.
7. Sử dụng Application Portfolio để so sánh danh mục theo ngân sách phí nộp hồ sơ; khoản phí này tách biệt với chi phí du học.

### Ý nghĩa trạng thái đánh giá

| Trạng thái | Ý nghĩa |
| --- | --- |
| 🟢 Requirements met | Dữ kiện đã cung cấp đáp ứng các điều kiện xét ban đầu đã được rà soát. |
| 🟡 More information needed / Needs review | Thiếu dữ kiện hoặc thông tin đánh giá đã xác minh để đưa ra kết luận chắc chắn. |
| 🔴 Requirements not met | Một điều kiện bắt buộc đã rà soát không được đáp ứng theo cấu trúc luật áp dụng. |
| ⚪ Not verified / evaluated | Chưa có kết quả xác nhận trong phạm vi đã phát hành. |

Thông tin chưa trả lời không tự động được xem là điều kiện không đạt. Thời hạn nộp hồ sơ, mức độ cạnh tranh học thuật, khả năng nhận tài trợ, tuyển sinh và quyết định trao học bổng được phân biệt với eligibility ban đầu.

### Demo cơ chế suy luận Prolog

Vào **My Profile → Demo & Testing** để tải hồ sơ giả định Bachelor, Coursework Master hoặc Research.

Ví dụ với Monash International Merit Scholarship, chạy Analyze với hồ sơ demo đầy đủ, sau đó thay đổi câu trả lời về thư mời nhập học vô điều kiện:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hồ sơ demo đầy đủ | Requirements met |
| Unconditional course offer = No | Requirements not met |
| Unconditional course offer = Unknown | More information needed |

Đánh giá lại bằng Prolog sau mỗi thay đổi và khôi phục dữ kiện gốc giữa các lần kiểm thử. Đây là hồ sơ giả định phục vụ kiểm thử, không phải hướng dẫn khai báo sai thông tin khi nộp hồ sơ thật.

## 7. Kiểm thử và nghiệm thu

Sau khi cài dependencies, chạy tại thư mục gốc:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m backend.app.knowledge_base_validator
.venv/bin/python -m scripts.audit_final_traceability_304 \
  --output reports/FINAL_TRACEABILITY_LOCAL.json
.venv/bin/python -m scripts.audit_mvp_release_1c4d235
.venv/bin/python -m scripts.demo_mvp_prolog_1c4d235 \
  --acceptance --output reports/MVP_PROLOG_ACCEPTANCE_LOCAL.json
(cd frontend && node --test tests/*.test.mjs)
(cd frontend && npm run build)
```

Đọc nội dung JSON nghiệm thu để kiểm tra kết quả SWI-Prolog thực tế và trạng thái nghiệm thu cuối cùng. Việc tạo được file báo cáo không đồng nghĩa mọi kiểm tra đã thành công. Kiểm tra truy vết cấu trúc không chứng nhận toàn bộ yêu cầu tuyển sinh, điều khoản tài trợ hoặc tính cập nhật trực tuyến của nguồn. Nghiệm thu API không thay thế kiểm thử trình duyệt.

Để kiểm thử trên trình duyệt bằng Playwright (tùy chọn), khởi chạy cả hai server trước, sau đó chạy:

```bash
cd frontend
npx playwright install chromium
SCHOLARPATH_URL=http://127.0.0.1:5173 \
  npx playwright test tests/final.browser.spec.mjs --workers=1
```

## 8. Giới hạn và tính trung thực học thuật

- ScholarPath là nguyên mẫu DSS phục vụ học thuật, không phải hệ thống tuyển sinh hay nộp hồ sơ học bổng chính thức.
- Các kỳ học bổng đã đóng hoặc hết hạn vẫn có thể dùng để mô phỏng chính sách. Tình trạng mở đơn không được đánh giá trực tiếp theo thời gian thực.
- Nguồn chính thức phản ánh bằng chứng tại thời điểm ghi nhận; chính sách có thể thay đổi.
- GPA và các chứng chỉ chỉ được đánh giá theo luật và phép quy đổi chính thức được hỗ trợ. Thiếu căn cứ quy đổi thì kết quả vẫn là Unknown.
- Kịch bản tài chính và xếp hạng đa tiêu chí hỗ trợ lựa chọn phương án, không phải xác suất được tuyển sinh hoặc nhận học bổng. Tài trợ chưa được xác nhận không phải nguồn thu chắc chắn.
- Tìm giáo sư hướng dẫn, đánh giá visa và lập lộ trình nộp hồ sơ nhiều bước nằm ngoài phạm vi MVP hiện tại. RAG/LLM không được sử dụng để quyết định điều kiện học bổng.

Sinh viên cần tham khảo trang học bổng và chương trình chính thức của đơn vị cấp học bổng trước khi nộp hồ sơ.

## 9. Nguồn dữ liệu và ghi nhận

Metadata nguồn học bổng và chương trình được lưu trong cơ sở tri thức. Ảnh campus có thông tin ghi nhận riêng trong manifest và file credits, chịu sự điều chỉnh của giấy phép tương ứng. Dự án phục vụ mục đích trình diễn và đánh giá học thuật.
