# Đặc tả Khung Đánh giá Đa chiều (Multi-dimensional Rubric) & Error Taxonomy

Tài liệu này là sản phẩm đặc tả cho **Cột mốc 1.2** của đồ án *"AI-Assisted Technical Reporting: Quality, Accuracy and Traceability"*.

## 1. Ba Trụ cột Đánh giá Tự động (0.0 – 1.0)

Điểm tổng hợp cuối cùng của một báo cáo kỹ thuật được tính theo trọng số chuẩn hóa tại `DOC20`:

$$\text{Overall} = 0.30 \times \text{Quality} + 0.40 \times \text{Accuracy} + 0.30 \times \text{Traceability}$$

### 1.1. Quality (Chất lượng nội dung — Trọng số 30%)
- **Structure Score (`0.35`)**: Tỷ lệ hiện diện 4 phân đoạn chuẩn hóa (`1. Mục tiêu và Phạm vi`, `2. Thông số và Kết quả Thực nghiệm`, `3. Phân tích Kỹ thuật và Đối chiếu`, `4. Kết luận và Khuyến nghị`).
- **Completeness Score (`0.45`)**: Độ phủ các nhận định trọng tâm (*key facts*) và số liệu kỳ vọng so với bộ chuẩn `eval_tasks.json`.
- **Clarity Score (`0.20`)**: Tỷ lệ câu có độ dài rõ ràng (35–280 ký tự) và trình bày cấu trúc danh sách/mục rõ ràng.

### 1.2. Accuracy (Độ chính xác thực tế / Faithfulness — Trọng số 40%)
- **Faithfulness (`0.45`)**: Tỷ lệ nhận định được chứng minh bởi đoạn nguồn (kết hợp kiểm chứng NLI + Số liệu + Độ tương đồng).
- **Numeric Accuracy (`0.25`)**: Tỷ lệ nhận định chứa số liệu/đơn vị khớp chính xác (hoặc quy đổi tương đương hợp lệ, vd `1.5 s == 1500 ms`) với đoạn nguồn.
- **Context Recall (`0.20`)**: Tỷ lệ phân đoạn nguồn kỳ vọng (`expected_chunk_ids`) được bộ truy xuất tìm trúng trong Top-K.
- **Context Precision (`0.10`)**: Tỷ lệ phân đoạn truy xuất thuộc đúng tài liệu gốc liên quan (`expected_doc_ids`).

### 1.3. Traceability (Khả năng truy xuất nguồn gốc — Trọng số 30%)
- **Citation Coverage (`0.35`)**: Tỷ lệ nhận định có gắn thẻ trích dẫn `[DOCxx_Cyy]` tồn tại trong chỉ mục.
- **Citation Precision (`0.35`)**: Trong các nhận định có thẻ trích dẫn, tỷ lệ thẻ thực sự hỗ trợ đúng nội dung (không gán nhầm nguồn `G4`, không sai số liệu `G1`/`G2`).
- **Citation Recall (`0.30`)**: Tỷ lệ nhận định vừa có thẻ nguồn hợp lệ vừa đạt trạng thái `VERIFIED`.

---

## 2. Thang đo Likert 5 mức độ cho Khảo sát Chuyên gia & Người dùng (Mục 2.2)

| Mức điểm | Nhãn đánh giá | Mô tả tiêu chí |
| :---: | :--- | :--- |
| **1** | Hoàn toàn không đạt | Thiếu thông tin nghiêm trọng, sai số liệu, không có trích dẫn nguồn. |
| **2** | Không đạt | Có nhiều lỗ hổng hoặc suy diễn mơ hồ, khó dò lại tài liệu gốc. |
| **3** | Đạt mức trung bình | Đủ ý chính nhưng còn thiếu đối chiếu hoặc trích dẫn chưa rõ ràng. |
| **4** | Tốt | Đầy đủ, số liệu khớp nguồn, truy vết thuận tiện tới đoạn tài liệu gốc. |
| **5** | Xuất sắc | Chuẩn mực báo cáo kỹ thuật, số liệu & trích dẫn chính xác tuyệt đối, giảm tải nhận thức rõ rệt. |

---

## 3. Hệ thống Phân loại Lỗi (Error Taxonomy Matrix)

| Mã lỗi | Tầng phát sinh | Mô tả kỹ thuật | Cơ chế phát hiện |
| :--- | :--- | :--- | :--- |
| `R1_Missing_Evidence_Chunk` | Retrieval Failure | Không tìm thấy phân đoạn chứa bằng chứng gốc trong Top-K | So sánh `retrieved_chunks` với `expected_chunk_ids` |
| `R2_Low_Relevance_Noise` | Retrieval Failure | Nhiễu tài liệu truy xuất cao (Context Precision < 40%) | Kiểm tra độ phủ tài liệu mục tiêu |
| `G1_Intrinsic_Numeric_Error` | Generation Failure | Sai lệch con số hoặc thông số so với tài liệu gốc | Bộ chuẩn hóa số liệu `numeric_checker.py` |
| `G2_Unit_Mismatch` | Generation Failure | Nhầm lẫn đơn vị đo (vd `215 ms` thành `215 s`, `MB` thành `GB`) | Bộ quy đổi đơn vị chuẩn (`UNIT_TABLE`) |
| `G3_Extrinsic_Hallucination` | Generation Failure | Suy diễn kết luận hoặc số liệu không tồn tại trong nguồn | NLI (`contradiction`/`neutral`) + `UNSUPPORTED_NUMBER` |
| `G4_Misattribution` | Generation Failure | Gắn thẻ `[DOCxx_Cyy]` trỏ sang đoạn không chứa thông tin đó | Truy tìm chéo tìm đúng đoạn nguồn gợi ý (`suggested_chunk_id`) |
| `G5_Broken_Or_Missing_Citation` | Generation Failure | Không có thẻ `[DOCxx_Cyy]` hoặc mã không tồn tại trong kho | Kiểm tra Regex + tra cứu `CorpusIndex` |
| `I1_Ambiguous_Or_Conflicting_Source` | Input Noise | Điểm truy xuất Top-3 trung bình thấp (< 0.14) | Bộ kiểm định đầu vào `validate_inputs()` |
| `I2_Table_Parse_Degradation` | Input Noise | Bảng Markdown có dấu hiệu lệch số cột | Kiểm tra cấu trúc bảng ở bước Input Validation |
