# Kiến trúc Hệ thống & Đặc tả REST API

Tài liệu đặc tả kỹ thuật cho **Cột mốc 2** của đồ án *"AI-Assisted Technical Reporting: Quality, Accuracy and Traceability"*.

## 1. Sơ đồ Luồng Xử lý (Architecture Flow)

```mermaid
flowchart LR
    U["Người dùng / Tác vụ Benchmark"] --> IV["Input Validation (I1, I2)"]
    Docs["Kho tài liệu (.md/.txt/.pdf)"] --> Chunk["Table-Aware Chunker [DOCxx_Cyy]"]
    Chunk --> Idx["Corpus Index (Dense Vector + BM25)"]

    IV --> Base["Baseline RAG: Dense Top-4 + Prompt cơ bản"]
    IV --> Prop["Proposed RAG: Hybrid RRF Top-6 + Prompt [DOCxx_Cyy]"]
    Idx --> Base
    Idx --> Prop

    Prop --> Verif["Verification Workflow (4 tầng)"]
    Verif --> L1["1. Citation Integrity"]
    Verif --> L2["2. Numeric & Unit Check"]
    Verif --> L3["3. Embedding Similarity"]
    Verif --> L4["4. NLI + Misattribution G4"]

    Base --> Eval["Evaluation & Error Taxonomy"]
    Verif --> Eval
    Verif --> UI["Web Split-View + A/B Survey MTTV"]
```

## 2. Cấu hình Bộ máy (Backends)
Hệ thống hỗ trợ chuyển đổi linh hoạt qua tệp `.env`:
- **LLM (`LLM_PROVIDER`)**: `auto` | `gemini` | `openai` | `groq` | `ollama` | `local_extractive`
- **Embedding (`EMBEDDING_BACKEND`)**: `auto` | `huggingface` (`intfloat/multilingual-e5-small`) | `tfidf_svd`
- **NLI (`NLI_BACKEND`)**: `auto` | `huggingface` (`MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`) | `heuristic`

## 3. Danh sách API Endpoints (`FastAPI`)

| Method | Endpoint | Mô tả |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Trạng thái hệ thống, backend LLM/Embedding/NLI đang dùng, số lượng tài liệu & lượt khảo sát. |
| `GET` | `/api/corpus` | Liệt kê toàn bộ tài liệu trong kho tham chiếu. |
| `GET` | `/api/corpus/{doc_id}` | Chi tiết tài liệu và danh sách phân đoạn `[DOCxx_Cyy]`. |
| `GET` | `/api/chunks/{chunk_id}` | Truy xuất trực tiếp 1 phân đoạn theo mã `DOCxx_Cyy`. |
| `POST` | `/api/corpus/upload` | Tải lên tệp `.md/.txt/.pdf` mới và tự động đánh chỉ mục lại. |
| `GET` | `/api/tasks` | Danh sách 30 tác vụ benchmark chuẩn hóa. |
| `POST` | `/api/generate/compare` | Chạy đối chứng song song Baseline RAG vs Proposed System, trả về báo cáo, verification và `evidence_map`. |
| `POST` | `/api/verify` | Kiểm chứng độc lập bất kỳ đoạn báo cáo nào (Live Sandbox). |
| `GET` | `/api/survey/scenarios` | Lấy 5 kịch bản khảo sát A/B với xáo trộn ngẫu nhiên ẩn danh. |
| `POST` | `/api/survey/submit` | Lưu phản hồi khảo sát kèm thời gian MTTV (giây) vào JSON/CSV và trả kết quả giải mật. |
| `GET` | `/api/survey/stats` | Thống kê tổng hợp khảo sát người dùng trực tiếp. |
| `GET` | `/api/experiments/summary` | Trả về bảng tổng hợp benchmark, ma trận Error Taxonomy và danh sách biểu đồ. |
| `POST` | `/api/experiments/run` | Chạy lại benchmark (toàn bộ 30 tác vụ hoặc `--limit`). |
