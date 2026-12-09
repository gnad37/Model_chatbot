"""Generate the 20-document Vietnamese technical corpus, 30 eval tasks, and 5 A/B survey scenarios."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import get_settings
from src.ingestion.chunker import chunk_corpus
from src.ingestion.loader import load_corpus_documents


CORPUS_DOCS: list[dict[str, str]] = [
    {
        "filename": "DOC01_llm_vietnamese_benchmark.md",
        "doc_id": "DOC01",
        "title": "Đánh giá hiệu năng các mô hình ngôn ngữ lớn cho báo cáo kỹ thuật tiếng Việt",
        "category": "LLM Benchmark",
        "version": "2.1",
        "date": "2026-09",
        "body": """# Đánh giá hiệu năng các mô hình ngôn ngữ lớn cho báo cáo kỹ thuật tiếng Việt

## 1. Mục tiêu và điều kiện thử nghiệm
Thử nghiệm đánh giá năm mô hình LLM phổ biến trên tập tác vụ tổng hợp báo cáo kỹ thuật tiếng Việt gồm 200 tài liệu chuẩn hóa. Các chỉ số được đo trên máy chủ thử nghiệm trang bị GPU RTX 3050 6GB VRAM (cho mô hình cục bộ 4-bit) và API thương mại tiêu chuẩn với nhiệt độ sinh `temperature = 0.1` và giới hạn ngữ cảnh đầu vào `8192 tokens`.

## 2. Bảng thông số thực nghiệm đa mô hình
| Mô hình | Chế độ triển khai | Độ chính xác VMLU | Độ trung thực RAG | Độ trễ trung bình | Tốc độ sinh | Chi phí / 1M tokens |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Gemini 2.5 Flash | Cloud API | 86.4% | 91.2% | 640 ms | 112.5 tok/s | $0.15 |
| GPT-4o-mini | Cloud API | 84.8% | 89.6% | 780 ms | 95.0 tok/s | $0.30 |
| Llama 3.3 70B | Groq API | 83.5% | 88.1% | 410 ms | 240.0 tok/s | $0.59 |
| Qwen2.5 7B Q4_K_M | Local Ollama | 76.2% | 83.4% | 1420 ms | 38.4 tok/s | $0.00 |
| Vistral 7B Q4_K_M | Local Ollama | 74.9% | 81.0% | 1580 ms | 34.2 tok/s | $0.00 |

## 3. Phân tích đánh đổi và khuyến nghị
Mô hình `Gemini 2.5 Flash` đạt độ trung thực RAG cao nhất ở mức 91.2% với chi phí chỉ $0.15 trên 1 triệu token. Khi yêu cầu dữ liệu nội bộ không rời khỏi máy cục bộ, `Qwen2.5 7B Q4_K_M` tiêu thụ khoảng 4.8 GB VRAM, phù hợp với GPU RTX 3050 6GB nhưng tốc độ sinh giảm còn 38.4 tok/s và tỷ lệ lỗi định dạng trích dẫn tăng thêm 6.8% so với API đám mây.
""",
    },
    {
        "filename": "DOC02_quantization_vram_rtx3050.md",
        "doc_id": "DOC02",
        "title": "Ảnh hưởng của lượng tử hóa FP16, INT8 và Q4_K_M trên GPU VRAM 6GB",
        "category": "Inference Optimization",
        "version": "1.4",
        "date": "2026-09",
        "body": """# Ảnh hưởng của lượng tử hóa FP16, INT8 và Q4_K_M trên GPU VRAM 6GB

## 1. Bối cảnh phần cứng phổ thông
Phần lớn máy tính cá nhân của kỹ sư và sinh viên sử dụng GPU có dung lượng bộ nhớ 6 GB đến 8 GB VRAM. Với mô hình 7B tham số, định dạng gốc FP16 đòi hỏi khoảng 14.4 GB VRAM nên không thể nạp hoàn toàn lên GPU 6 GB và buộc phải chia tải sang CPU RAM, gây nghẽn băng thông PCIe.

## 2. Kết quả đo bộ nhớ và suy giảm chất lượng
| Cấu hình lượng tử hóa | VRAM sử dụng | Độ trễ token đầu (TTFT) | Tốc độ sinh | Perplexity tiếng Việt | Suy giảm độ chính xác |
| :--- | :--- | :--- | :--- | :--- | :--- |
| FP16 (Offload 55% CPU) | 5.9 GB | 1840 ms | 4.6 tok/s | 6.12 | 0.0% |
| INT8 (Q8_0) | 7.6 GB | 920 ms | 14.2 tok/s | 6.18 | 0.4% |
| Q4_K_M (Full GPU) | 4.8 GB | 215 ms | 38.4 tok/s | 6.41 | 1.9% |
| Q4_0 (Full GPU) | 4.2 GB | 190 ms | 43.1 tok/s | 6.79 | 3.7% |

## 3. Khuyến nghị cấu hình triển khai
Định dạng `Q4_K_M` là điểm cân bằng tối ưu cho GPU 6 GB VRAM vì giữ được dung lượng dưới ngưỡng 5.0 GB (còn dư 1.2 GB cho KV Cache ngữ cảnh 4096 tokens) và tốc độ 38.4 tok/s nhanh gấp 8.3 lần so với FP16 offload CPU, trong khi mức suy giảm độ chính xác chỉ là 1.9%.
""",
    },
    {
        "filename": "DOC03_embedding_models_vietnamese.md",
        "doc_id": "DOC03",
        "title": "So sánh mô hình Embedding đa ngữ cho truy xuất tài liệu kỹ thuật",
        "category": "Information Retrieval",
        "version": "1.2",
        "date": "2026-09",
        "body": """# So sánh mô hình Embedding đa ngữ cho truy xuất tài liệu kỹ thuật

## 1. Đặc thù thuật ngữ và số liệu kỹ thuật
Truy xuất báo cáo kỹ thuật tiếng Việt thường chứa đồng thời tiếng Việt có dấu, thuật ngữ tiếng Anh viết tắt (như `TTFT`, `MTTV`, `P95`) và các cặp giá trị-đơn vị (`18.5 ms`, `4.8 GB`). Mô hình embedding thuần tiếng Anh thường mất ngữ nghĩa ở các cụm tiếng Việt, trong khi mô hình đa ngữ nhẹ giúp cân bằng tốc độ và độ phủ.

## 2. Kết quả benchmark trên tập 500 truy vấn kỹ thuật
| Mô hình Embedding | Số chiều vector | Recall@5 | MRR@10 | Thời gian nhúng 1000 chunks | RAM tiêu thụ |
| :--- | :--- | :--- | :--- | :--- | :--- |
| BAAI/bge-m3 | 1024 | 89.4% | 0.812 | 42.5 s | 2.4 GB |
| intfloat/multilingual-e5-small | 384 | 84.1% | 0.758 | 11.2 s | 0.6 GB |
| paraphrase-multilingual-MiniLM-L12-v2 | 384 | 79.6% | 0.704 | 9.8 s | 0.5 GB |
| TF-IDF + Char-Ngram SVD | 256 | 74.5% | 0.652 | 0.9 s | 0.1 GB |

## 3. Nhận xét triển khai
`BAAI/bge-m3` đạt Recall@5 cao nhất ở mức 89.4% nhưng tiêu tốn 2.4 GB RAM và mất 42.5 s cho 1000 chunks trên CPU. Trong môi trường máy trạm hạn chế tài nguyên hoặc cần khởi động nhanh, `intfloat/multilingual-e5-small` đạt 84.1% Recall@5 chỉ với 0.6 GB RAM, còn phương pháp `TF-IDF + Char-Ngram SVD` là phương án dự phòng cực nhẹ hoàn tất trong 0.9 s.
""",
    },
    {
        "filename": "DOC04_hybrid_search_rrf.md",
        "doc_id": "DOC04",
        "title": "Hiệu quả của Hybrid Search (BM25 + Dense Vector) và Reciprocal Rank Fusion",
        "category": "Information Retrieval",
        "version": "1.5",
        "date": "2026-09",
        "body": """# Hiệu quả của Hybrid Search (BM25 + Dense Vector) và Reciprocal Rank Fusion

## 1. Hạn chế của tìm kiếm vector đơn thuần
Tìm kiếm ngữ nghĩa thuần túy bằng Dense Vector thường gặp khó khăn khi truy vấn chứa mã định danh chính xác như `DOC04_C02`, mã lỗi `HTTP 503`, hoặc số liệu cụ thể `94.2%`. Ngược lại, chỉ dùng BM25 lại bỏ sót các câu hỏi diễn đạt đồng nghĩa như "thời gian phản hồi chậm nhất" thay cho "độ trễ P99".

## 2. Kết quả đối chứng các chiến lược truy xuất
| Phương pháp truy xuất | Top-K | Context Recall | Context Precision | Độ trễ truy vấn | Tỷ lệ khớp mã định danh |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Dense Vector đơn thuần (Baseline) | 4 | 71.8% | 64.5% | 14 ms | 58.0% |
| BM25 đơn thuần | 4 | 73.2% | 67.1% | 6 ms | 92.4% |
| Hybrid BM25 + Dense (RRF k=60) | 6 | 88.6% | 79.4% | 21 ms | 96.5% |
| Hybrid + Cross-Encoder Reranker | 6 | 92.1% | 86.8% | 148 ms | 97.2% |

## 3. Tác động tới chất lượng báo cáo đầu ra
Việc chuyển từ Dense Vector Top-4 sang Hybrid BM25 + Dense với Reciprocal Rank Fusion (RRF `k=60`) và Top-6 giúp nâng Context Recall từ 71.8% lên 88.6% (tăng 16.8 điểm phần trăm) trong khi độ trễ truy vấn chỉ tăng thêm 7 ms, đạt mức 21 ms.
""",
    },
    {
        "filename": "DOC05_chunking_strategies_tables.md",
        "doc_id": "DOC05",
        "title": "So sánh chiến lược phân đoạn văn bản và bảo toàn bảng số liệu kỹ thuật",
        "category": "Data Ingestion",
        "version": "1.3",
        "date": "2026-09",
        "body": """# So sánh chiến lược phân đoạn văn bản và bảo toàn bảng số liệu kỹ thuật

## 1. Vấn đề đứt gãy bảng biểu trong RAG tiêu chuẩn
Phân đoạn theo độ dài ký tự cố định (Fixed-size chunking) thường cắt ngang giữa bảng Markdown hoặc tách tiêu đề cột khỏi các dòng dữ liệu bên dưới. Khi bảng bị vỡ, LLM đọc thiếu tên cột hoặc nhầm giá trị của cấu hình A sang cấu hình B, làm phát sinh lỗi sai lệch số liệu nghiêm trọng.

## 2. Thực nghiệm bốn phương pháp phân đoạn
| Chiến lược phân đoạn | Kích thước mục tiêu | Tỷ lệ vỡ bảng | Độ chính xác trích số | Citation Recall | Số chunk trung bình / tài liệu |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Fixed-size 500 ký tự | 500 ký tự | 42.0% | 68.5% | 61.2% | 11.4 |
| Recursive 800 ký tự | 800 ký tự | 26.5% | 77.4% | 71.8% | 7.2 |
| Section-aware + Table-preserving | 900 ký tự | 0.0% | 93.8% | 89.4% | 5.8 |
| Semantic Sliding Window | 1000 ký tự | 12.0% | 85.1% | 80.5% | 6.1 |

## 3. Thiết kế bộ phân đoạn chuẩn hóa
Phân đoạn theo cấu trúc đề mục kết hợp giữ nguyên vẹn khối bảng (`Section-aware + Table-preserving`) triệt tiêu hoàn toàn hiện tượng vỡ bảng xuống 0.0%, nâng độ chính xác trích xuất số liệu từ 68.5% lên 93.8% và giảm số lượng chunk thừa trên mỗi tài liệu xuống còn 5.8 chunks.
""",
    },
    {
        "filename": "DOC06_vector_databases_comparison.md",
        "doc_id": "DOC06",
        "title": "Đánh giá hiệu năng các cơ sở dữ liệu Vector (FAISS, ChromaDB, Qdrant, pgvector)",
        "category": "Infrastructure",
        "version": "1.1",
        "date": "2026-09",
        "body": """# Đánh giá hiệu năng các cơ sở dữ liệu Vector (FAISS, ChromaDB, Qdrant, pgvector)

## 1. Yêu cầu lưu trữ chỉ mục và metadata truy vết
Hệ thống báo cáo kỹ thuật có khả năng truy vết đòi hỏi cơ sở dữ liệu vector lưu trữ đồng thời vector 384–1024 chiều và bộ lọc metadata gồm `doc_id`, `chunk_id`, `section_title` và cờ `has_table`. Thử nghiệm được tiến hành trên tập dữ liệu 50.000 chunks với vector 384 chiều.

## 2. Bảng đo thông lượng và độ trễ truy vấn
| Hệ quản trị Vector | P50 Độ trễ | P95 Độ trễ | QPS tối đa | RAM tiêu thụ (50k chunks) | Hỗ trợ lọc Metadata |
| :--- | :--- | :--- | :--- | :--- | :--- |
| FAISS FlatIP (In-memory) | 2.4 ms | 4.1 ms | 1850 req/s | 180 MB | Hạn chế (cần ánh xạ ngoài) |
| Qdrant (HNSW + Payload) | 5.8 ms | 11.2 ms | 940 req/s | 310 MB | Rất tốt (lọc trước & sau) |
| ChromaDB (Local Persistent) | 9.5 ms | 18.7 ms | 420 req/s | 390 MB | Tốt |
| PostgreSQL pgvector (HNSW) | 12.1 ms | 24.5 ms | 360 req/s | 440 MB | Rất tốt (chuẩn SQL) |

## 3. Lựa chọn theo quy mô dự án
Ở quy mô nguyên mẫu đồ án dưới 50.000 chunks, chỉ mục vector lưu cục bộ bằng NumPy/FAISS kết hợp tệp JSON metadata tiêu tốn chỉ 180 MB RAM với độ trễ P95 là 4.1 ms. Khi mở rộng lên dịch vụ doanh nghiệp đa người dùng cần lọc quyền truy cập theo phòng ban, `Qdrant` đạt 940 req/s và độ trễ P95 là 11.2 ms.
""",
    },
    {
        "filename": "DOC07_nli_hallucination_verification.md",
        "doc_id": "DOC07",
        "title": "Kiểm chứng tính trung thực báo cáo bằng mô hình NLI và đối chiếu đa tầng",
        "category": "Verification",
        "version": "2.0",
        "date": "2026-09",
        "body": """# Kiểm chứng tính trung thực báo cáo bằng mô hình NLI và đối chiếu đa tầng

## 1. Cơ chế suy diễn ngôn ngữ tự nhiên (Natural Language Inference)
Mô hình NLI phân loại mối quan hệ giữa đoạn bằng chứng gốc (`Premise`) và nhận định trong báo cáo (`Hypothesis`) thành ba nhãn: `Entailment` (được hỗ trợ), `Neutral` (không đủ căn cứ) và `Contradiction` (mâu thuẫn). Tuy nhiên, NLI đơn thuần thường nhạy cảm kém với sai lệch số thập phân nhỏ như `91.2%` bị biến thành `94.2%`.

## 2. Kết quả phát hiện lỗi của từng tầng kiểm chứng
| Tầng kiểm chứng | F1 phát hiện sai số liệu | F1 phát hiện suy diễn quá đà | F1 phát hiện gán sai nguồn | Độ trễ / 10 nhận định |
| :--- | :--- | :--- | :--- | :--- |
| Chỉ dùng Cosine Similarity | 41.2% | 58.6% | 52.0% | 18 ms |
| Chỉ dùng mDeBERTa-v3 NLI | 56.4% | 83.2% | 74.5% | 420 ms |
| Regex Số liệu + Đơn vị | 95.8% | 22.0% | 68.4% | 4 ms |
| Quy trình kết hợp 4 tầng | 96.4% | 86.7% | 89.2% | 445 ms |

## 3. Kết luận thiết kế Verification Workflow
Kết hợp đồng thời bốn tầng kiểm tra gồm: tính hợp lệ mã `[DocID_ChunkID]`, chuẩn hóa số liệu-đơn vị, độ tương đồng ngữ nghĩa và phân loại NLI nâng chỉ số F1 phát hiện sai số liệu lên 96.4% và gán sai nguồn lên 89.2%, với tổng thời gian kiểm chứng chỉ khoảng 445 ms cho một báo cáo 10 nhận định.
""",
    },
    {
        "filename": "DOC08_error_taxonomy_rag_reporting.md",
        "doc_id": "DOC08",
        "title": "Hệ thống phân loại lỗi (Error Taxonomy) trong báo cáo kỹ thuật LLM-RAG",
        "category": "Evaluation Standard",
        "version": "1.6",
        "date": "2026-09",
        "body": """# Hệ thống phân loại lỗi (Error Taxonomy) trong báo cáo kỹ thuật LLM-RAG

## 1. Ba nhóm nguyên nhân gốc rễ
Để bóc tách rành mạch trách nhiệm giữa tầng truy xuất, tầng sinh văn bản và chất lượng dữ liệu đầu vào, hệ thống phân loại mọi sai sót thành chín mã lỗi thuộc ba nhóm: Lỗi tầng truy xuất (`R1`, `R2`), Lỗi tầng suy diễn tạo sinh (`G1` đến `G5`) và Nhiễu dữ liệu đầu vào (`I1`, `I2`).

## 2. Phân bố tỷ lệ lỗi trước và sau khi áp dụng kiểm chứng
| Mã lỗi | Mô tả lỗi | Tỷ lệ ở Baseline RAG | Tỷ lệ ở Proposed System | Tỷ lệ được chặn/cảnh báo tự động |
| :--- | :--- | :--- | :--- | :--- |
| R1_Missing_Evidence_Chunk | Không truy xuất được đoạn bằng chứng gốc | 18.4% | 6.2% | 82.0% |
| G1_Intrinsic_Numeric_Error | Sai lệch con số hoặc thông số kỹ thuật | 14.8% | 2.1% | 96.4% |
| G2_Unit_Mismatch | Nhầm lẫn đơn vị đo (ms sang s, MB sang GB) | 7.2% | 0.8% | 98.0% |
| G3_Extrinsic_Hallucination | Suy diễn kết luận không có trong nguồn | 21.5% | 4.3% | 86.7% |
| G4_Misattribution | Gắn thẻ trích dẫn sang sai đoạn tài liệu | 16.0% | 3.5% | 89.2% |
| G5_Broken_Or_Missing_Citation | Thiếu trích dẫn hoặc mã nguồn không tồn tại | 89.0% | 1.4% | 100.0% |

## 3. Ý nghĩa đối với rà soát viên kỹ thuật
Nhờ chuẩn hóa Error Taxonomy, tỷ lệ thiếu hoặc gãy trích dẫn (`G5`) giảm từ 89.0% ở Baseline xuống 1.4% ở hệ thống đề xuất, đồng thời 96.4% lỗi sai số liệu (`G1`) và 98.0% lỗi nhầm đơn vị (`G2`) được hệ thống tô sáng cảnh báo trước khi gửi đến chuyên gia nghiệm thu.
""",
    },
    {
        "filename": "DOC09_inference_engines_vllm_llamacpp.md",
        "doc_id": "DOC09",
        "title": "Benchmark các Inference Engine phục vụ LLM: vLLM, TensorRT-LLM và llama.cpp",
        "category": "Inference Optimization",
        "version": "1.2",
        "date": "2026-09",
        "body": """# Benchmark các Inference Engine phục vụ LLM: vLLM, TensorRT-LLM và llama.cpp

## 1. Kịch bản tải đồng thời trên máy chủ
Khi nhiều thành viên hoặc dịch vụ cùng gửi yêu cầu sinh báo cáo kỹ thuật, cơ chế Continuous Batching và PagedAttention đóng vai trò quyết định thông lượng. Thử nghiệm đo khả năng phục vụ mô hình 7B với tải 16 người dùng đồng thời trên máy chủ GPU 24 GB VRAM (RTX 4090) và so sánh với chạy đơn lẻ trên RTX 3050 6 GB.

## 2. Bảng hiệu năng các Inference Engine
| Engine | Phần cứng thử nghiệm | Tải đồng thời | Thông lượng tổng | Độ trễ P95 hoàn tất báo cáo | RAM/VRAM đỉnh |
| :--- | :--- | :--- | :--- | :--- | :--- |
| TensorRT-LLM (FP8/INT8) | RTX 4090 24GB | 16 requests | 1240 tok/s | 1.45 s | 16.2 GB |
| vLLM (AWQ 4-bit) | RTX 4090 24GB | 16 requests | 980 tok/s | 1.82 s | 14.8 GB |
| Ollama / llama.cpp (Q4_K_M) | RTX 4090 24GB | 4 requests | 215 tok/s | 3.10 s | 6.4 GB |
| Ollama / llama.cpp (Q4_K_M) | RTX 3050 6GB | 1 request | 38.4 tok/s | 6.85 s | 4.8 GB |

## 3. Kết luận chọn công cụ
Với môi trường cá nhân hoặc phòng thí nghiệm dùng GPU 6 GB VRAM, `Ollama` dựa trên `llama.cpp` là lựa chọn khả thi nhất vì chỉ chiếm 4.8 GB VRAM. Đối với triển khai tập trung cho toàn doanh nghiệp cần phục vụ 16 yêu cầu đồng thời, `vLLM` đạt 980 tok/s và độ trễ P95 là 1.82 s, nhanh gấp 4.5 lần so với Ollama trên cùng phần cứng.
""",
    },
    {
        "filename": "DOC10_api_gateway_fastapi_node_go.md",
        "doc_id": "DOC10",
        "title": "Đánh giá kiến trúc API Backend cho hệ thống RAG: FastAPI, Node.js và Go Fiber",
        "category": "Backend Architecture",
        "version": "1.0",
        "date": "2026-09",
        "body": """# Đánh giá kiến trúc API Backend cho hệ thống RAG: FastAPI, Node.js và Go Fiber

## 1. Vai trò tầng điều phối API
Tầng API Backend chịu trách nhiệm nhận truy vấn từ giao diện người dùng, gọi bộ truy xuất Hybrid Search, giao tiếp bất đồng bộ với LLM, chạy quy trình kiểm chứng NLI/Numeric và ghi nhật ký log JSON/CSV.

## 2. Kết quả kiểm thử chịu tải 200 kết nối đồng thời
| Framework | Ngôn ngữ | Thông lượng API Proxy | Độ trễ P99 tầng Gateway | RAM cơ sở | Hỗ trợ thư viện AI/NLP |
| :--- | :--- | :--- | :--- | :--- | :--- |
| FastAPI (Uvicorn + Async) | Python 3.11 | 2450 req/s | 28.4 ms | 145 MB | Trực tiếp (PyTorch, scikit-learn) |
| Fastify / Node.js 22 | TypeScript | 4120 req/s | 16.2 ms | 110 MB | Hạn chế (phải gọi service Python riêng) |
| Go Fiber | Go 1.23 | 8950 req/s | 6.8 ms | 42 MB | Hạn chế (phải gọi gRPC sang Python) |

## 3. Lý do chọn FastAPI cho nguyên mẫu đồ án
Dù Go Fiber đạt 8950 req/s, toàn bộ hệ sinh thái phân đoạn văn bản, BM25, scikit-learn, HuggingFace NLI và xuất thống kê Pandas đều viết bằng Python. Sử dụng `FastAPI` đạt 2450 req/s với độ trễ P99 là 28.4 ms, hoàn toàn dư sức cho tải khảo sát 45 người đồng thời mà không cần tách thêm microservice phức tạp.
""",
    },
    {
        "filename": "DOC11_databases_metadata_logging.md",
        "doc_id": "DOC11",
        "title": "So sánh hệ quản trị dữ liệu lưu vết Metadata và Nhật ký thực nghiệm",
        "category": "Infrastructure",
        "version": "1.3",
        "date": "2026-09",
        "body": """# So sánh hệ quản trị dữ liệu lưu vết Metadata và Nhật ký thực nghiệm

## 1. Cấu trúc dữ liệu truy vết
Mỗi phiên sinh báo cáo cần lưu trữ danh sách chunks đã truy xuất, điểm số từng tầng kiểm chứng, phản hồi người dùng khảo sát A/B và thời gian xác minh MTTV. Thử nghiệm đối chiếu ba hệ quản trị phổ biến ở kịch bản 10.000 bản ghi log phức tạp có trường JSON lồng nhau.

## 2. Bảng hiệu năng ghi và truy vấn tổng hợp
| Hệ quản trị | Thông lượng ghi log | Độ trễ truy vấn JSON lồng nhau | Độ trễ tổng hợp 10k bản ghi | Chi phí vận hành |
| :--- | :--- | :--- | :--- | :--- |
| PostgreSQL 16 (JSONB + GIN) | 3800 writes/s | 8.4 ms | 42.0 ms | Trung bình |
| MongoDB 7.0 | 5200 writes/s | 6.1 ms | 35.5 ms | Trung bình |
| SQLite (WAL mode) + JSON | 1950 writes/s | 11.2 ms | 54.0 ms | Rất thấp (nhúng file) |
| MySQL 8.0 (JSON) | 2750 writes/s | 14.8 ms | 68.5 ms | Trung bình |

## 3. Kết luận thực tế
Với quy mô đồ án nghiên cứu và khảo sát dưới 100.000 bản ghi, `SQLite (WAL mode)` hoặc tệp `JSON/CSV` chuẩn hóa đạt độ trễ tổng hợp 54.0 ms mà không cần cài đặt dịch vụ cơ sở dữ liệu nền. Khi nâng cấp lên hệ thống sản phẩm đa cụm máy chủ, `PostgreSQL 16` với kiểu `JSONB` mang lại 3800 writes/s và đảm bảo tính toàn vẹn giao dịch ACID.
""",
    },
    {
        "filename": "DOC12_redis_semantic_cache.md",
        "doc_id": "DOC12",
        "title": "Tối ưu chi phí và độ trễ bằng Semantic Cache với Redis Stack",
        "category": "Performance Optimization",
        "version": "1.1",
        "date": "2026-09",
        "body": """# Tối ưu chi phí và độ trễ bằng Semantic Cache với Redis Stack

## 1. Nguyên lý bộ nhớ đệm ngữ nghĩa
Nhiều kỹ sư thường đặt các câu hỏi tương đồng về mặt ý nghĩa như "So sánh độ trễ Q4_K_M và INT8" và "Độ trễ khác nhau thế nào giữa INT8 với Q4_K_M". Thay vì gọi lại LLM từ đầu mất hàng giây và tốn phí API, Semantic Cache đối chiếu vector câu hỏi với ngưỡng tương đồng cosine `>= 0.92`.

## 2. Hiệu quả đo được trên 1000 truy vấn lặp lại có biến thể
| Cấu hình Cache | Tỷ lệ Cache Hit | Độ trễ trung bình toàn hệ thống | Chi phí LLM trên 1000 truy vấn | Rủi ro trả lời sai ngữ cảnh |
| :--- | :--- | :--- | :--- | :--- |
| Không sử dụng Cache | 0.0% | 1450 ms | $2.40 | 0.0% |
| Exact-match Redis (MD5) | 14.5% | 1245 ms | $2.05 | 0.0% |
| Semantic Cache (ngưỡng 0.92) | 41.8% | 855 ms | $1.40 | 1.2% |
| Semantic Cache (ngưỡng 0.85) | 56.0% | 650 ms | $1.06 | 6.8% |

## 3. Ngưỡng an toàn cho báo cáo kỹ thuật
Ngưỡng cosine `0.92` giúp đạt tỷ lệ Cache Hit 41.8%, giảm chi phí API từ $2.40 xuống $1.40 (tiết kiệm 41.7%) và giảm độ trễ trung bình từ 1450 ms xuống 855 ms mà rủi ro lệch ngữ cảnh chỉ là 1.2%. Ngược lại, hạ ngưỡng xuống `0.85` làm rủi ro trả nhầm báo cáo tăng vọt lên 6.8%.
""",
    },
    {
        "filename": "DOC13_onprem_vs_cloud_tco.md",
        "doc_id": "DOC13",
        "title": "Phân tích chi phí sở hữu (TCO) giữa triển khai LLM On-Premise và Cloud API",
        "category": "Cost & TCO",
        "version": "1.2",
        "date": "2026-09",
        "body": """# Phân tích chi phí sở hữu (TCO) giữa triển khai LLM On-Premise và Cloud API

## 1. Giả định bài toán tài chính 12 tháng
Một nhóm kỹ thuật gồm 30 kỹ sư cần sinh và kiểm chứng trung bình 1.500 báo cáo kỹ thuật mỗi tháng (mỗi báo cáo khoảng 12.000 tokens đầu vào RAG + 1.500 tokens đầu ra, tương đương 20.25 triệu tokens/tháng). Phân tích so sánh chi phí tổng cộng trong 12 tháng giữa Cloud API, thuê GPU Cloud và đầu tư máy chủ On-Premise.

## 2. Bảng tổng hợp chi phí 12 tháng (quy đổi triệu VND)
| Phương án triển khai | Chi phí đầu tư ban đầu | Chi phí vận hành / tháng | Tổng chi phí 12 tháng | Độ trễ trung bình | Mức kiểm soát bảo mật dữ liệu |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Cloud API (Gemini 2.5 Flash) | 0 triệu | 0.35 triệu | 4.2 triệu | 640 ms | Phụ thuộc nhà cung cấp |
| Cloud API (GPT-4o) | 0 triệu | 3.80 triệu | 45.6 triệu | 920 ms | Phụ thuộc nhà cung cấp |
| Thuê GPU Cloud (1x L4 24GB) | 0 triệu | 11.50 triệu | 138.0 triệu | 520 ms | Khá cao (VPC riêng) |
| Máy chủ On-Premise (RTX 4090) | 78.0 triệu | 1.60 triệu | 97.2 triệu | 480 ms | Tuyệt đối (nội bộ 100%) |

## 3. Nhận định kinh tế kỹ thuật
Ở lưu lượng 1.500 báo cáo/tháng, Cloud API `Gemini 2.5 Flash` chỉ tốn khoảng 4.2 triệu VND trong cả năm (0.35 triệu/tháng), thấp hơn 23 lần so với đầu tư máy chủ RTX 4090 (97.2 triệu VND/năm). Phương án On-Premise chỉ hiệu quả về tài chính hoặc bắt buộc khi dữ liệu có tính bảo mật tuyệt đối không được phép truyền ra ngoài mạng nội bộ.
""",
    },
    {
        "filename": "DOC14_pdf_table_extraction_benchmark.md",
        "doc_id": "DOC14",
        "title": "Đánh giá công cụ trích xuất bảng số liệu từ tài liệu PDF kỹ thuật",
        "category": "Data Ingestion",
        "version": "1.1",
        "date": "2026-09",
        "body": """# Đánh giá công cụ trích xuất bảng số liệu từ tài liệu PDF kỹ thuật

## 1. Nguy cơ nhiễu từ dữ liệu đầu vào (Input Noise I2)
Tài liệu kỹ thuật thực tế thường lưu ở định dạng PDF có bảng nhiều cột hoặc ô gộp. Nếu công cụ trích xuất đọc sai thứ tự cột, dữ liệu đầu vào vector DB sẽ bị xáo trộn ngay từ gốc (`I2_Table_Parse_Degradation`), khiến tầng sinh văn bản dù trung thực cũng trích nhầm số liệu.

## 2. Kết quả thử nghiệm trên 80 bảng kỹ thuật PDF phức tạp
| Công cụ trích xuất | Độ chính xác cấu trúc bảng (TEDS) | Tỷ lệ sai lệch số sau parse | Tốc độ xử lý / trang | Yêu cầu GPU |
| :--- | :--- | :--- | :--- | :--- |
| pypdf (Text-only) | 61.4% | 19.5% | 12 ms | Không |
| pdfplumber (Rule-based) | 82.8% | 6.4% | 85 ms | Không |
| PyMuPDF (fitz blocks) | 80.5% | 7.8% | 24 ms | Không |
| Docling / Layout OCR | 94.6% | 1.2% | 680 ms | Khuyến nghị |

## 3. Biện pháp phòng ngừa trong pipeline
Sử dụng `pypdf` chỉ đạt 61.4% điểm TEDS và gây sai lệch tới 19.5% số liệu bảng phức tạp. Để đạt độ tin cậy cao mà vẫn chạy được không cần GPU, nên ưu tiên chuyển tài liệu chuẩn sang Markdown có cấu trúc hoặc kết hợp `pdfplumber` (82.8% TEDS) cùng bước kiểm định chất lượng đầu vào tự động.
""",
    },
    {
        "filename": "DOC15_reranker_cross_encoder_impact.md",
        "doc_id": "DOC15",
        "title": "Tác động của Cross-Encoder Reranker tới độ chính xác truy xuất RAG",
        "category": "Information Retrieval",
        "version": "1.0",
        "date": "2026-09",
        "body": """# Tác động của Cross-Encoder Reranker tới độ chính xác truy xuất RAG

## 1. Vai trò của tầng Rerank hai pha
Trong truy xuất hai pha, pha đầu (Bi-Encoder + BM25) lấy nhanh top 20 đoạn ứng viên trong 20 ms, sau đó pha hai dùng Cross-Encoder chấm điểm tương tác chéo từng cặp `(Truy vấn, Đoạn văn)` để lọc lấy Top-6 tinh gọn nhất đưa vào LLM.

## 2. Đối chiếu trước và sau khi bật Reranker
| Cấu hình | NDCG@5 | Context Precision | Tỷ lệ nhiễu ngữ cảnh | Độ trễ bổ sung |
| :--- | :--- | :--- | :--- | :--- |
| Hybrid RRF (không Reranker) | 0.784 | 79.4% | 20.6% | 0 ms |
| Hybrid + bge-reranker-v2-m3 (CPU) | 0.879 | 88.5% | 11.5% | 640 ms |
| Hybrid + bge-reranker-v2-m3 (GPU RTX 3050) | 0.879 | 88.5% | 11.5% | 115 ms |

## 3. Phân tích chi phí độ trễ
Bật `bge-reranker-v2-m3` nâng Context Precision từ 79.4% lên 88.5% và giảm gần một nửa lượng nhiễu ngữ cảnh xuống còn 11.5%. Trên GPU RTX 3050, chi phí thời gian chỉ tăng thêm 115 ms, hoàn toàn chấp nhận được đối với tác vụ viết báo cáo kỹ thuật không yêu cầu thời gian thực dưới 100 ms.
""",
    },
    {
        "filename": "DOC16_prompt_engineering_citation_grounding.md",
        "doc_id": "DOC16",
        "title": "Kỹ thuật Prompt Engineering ép buộc trích dẫn hạt mịn và giảm suy diễn",
        "category": "Generation Control",
        "version": "1.4",
        "date": "2026-09",
        "body": """# Kỹ thuật Prompt Engineering ép buộc trích dẫn hạt mịn và giảm suy diễn

## 1. So sánh Prompt tự do và Prompt ràng buộc chứng cứ
Khi nhận cùng một tập tài liệu ngữ cảnh, Prompt RAG thông thường chỉ yêu cầu viết báo cáo rõ ràng nên mô hình hay trộn kiến thức tiền huấn luyện vào phần kết luận. Ngược lại, Prompt có cấu trúc bắt buộc gắn thẻ `[DOCxx_Cyy]` ngay cuối mỗi câu và quy tắc "Nếu không có số liệu trong ngữ cảnh thì ghi rõ chưa có dữ liệu" ép mô hình neo vào bằng chứng.

## 2. Kết quả thử nghiệm A/B thiết kế Prompt trên Gemini 2.5 Flash
| Chiến lược Prompt | Citation Coverage | Citation Precision | Tỷ lệ suy diễn ngoại lai | Điểm cấu trúc báo cáo |
| :--- | :--- | :--- | :--- | :--- |
| Prompt RAG cơ bản (không thẻ nguồn) | 8.5% | 12.0% | 19.8% | 3.9 / 5 |
| Prompt có ví dụ Few-shot + thẻ ID | 94.2% | 84.6% | 7.4% | 4.5 / 5 |
| Prompt chuẩn 4 mục + Negative Constraint | 98.5% | 91.8% | 3.6% | 4.8 / 5 |

## 3. Quy tắc viết Prompt cho báo cáo kỹ thuật
Áp dụng đồng thời cấu trúc bốn phần cố định và ràng buộc phủ định (cấm tự suy diễn khi thiếu dữ liệu) đưa Citation Coverage lên 98.5%, Citation Precision lên 91.8% và giảm tỷ lệ suy diễn ngoại lai xuống còn 3.6%, gấp 5.5 lần mức an toàn so với Prompt cơ bản.
""",
    },
    {
        "filename": "DOC17_observability_prometheus_logging.md",
        "doc_id": "DOC17",
        "title": "Giám sát vận hành và thu thập nhật ký tự động cho hệ thống LLM-RAG",
        "category": "Monitoring & Ops",
        "version": "1.0",
        "date": "2026-09",
        "body": """# Giám sát vận hành và thu thập nhật ký tự động cho hệ thống LLM-RAG

## 1. Các chỉ số cần ghi nhận tự động (Automated System Logging)
Để phục vụ phân tích định lượng và truy nguyên nguyên nhân lỗi, mọi lượt sinh báo cáo phải xuất nhật ký cấu trúc JSON/CSV gồm: thời gian xử lý từng khâu, danh sách `chunk_id` truy xuất, điểm Faithfulness, Citation Precision/Recall và danh sách câu bị tầng Verification đánh dấu cảnh báo.

## 2. Chi phí tài nguyên của các giải pháp giám sát
| Giải pháp thu thập log & metric | Overhead độ trễ / request | Dung lượng lưu trữ / 10k lượt | Khả năng xuất CSV thống kê | Độ phức tạp thiết lập |
| :--- | :--- | :--- | :--- | :--- |
| Structured JSON/CSV Logger nội bộ | 1.8 ms | 48 MB | Trực tiếp (sẵn Pandas) | Rất thấp |
| Prometheus + Grafana + Loki | 4.5 ms | 72 MB | Qua API truy vấn | Trung bình |
| Langfuse (Self-hosted Docker) | 18.0 ms | 165 MB | Hỗ trợ xuất thủ công | Cao |

## 3. Lựa chọn cho thực nghiệm nghiên cứu
Logger cấu trúc JSON/CSV nội bộ chỉ gây overhead 1.8 ms cho mỗi lượt chạy, chiếm 48 MB cho 10.000 báo cáo và cho phép nạp thẳng vào script Pandas để tính trung bình, độ lệch chuẩn và vẽ biểu đồ ma trận phân loại lỗi ngay lập tức.
""",
    },
    {
        "filename": "DOC18_security_prompt_injection_rag.md",
        "doc_id": "DOC18",
        "title": "An toàn dữ liệu và phòng chống Prompt Injection gián tiếp trong kho tài liệu RAG",
        "category": "Security",
        "version": "1.2",
        "date": "2026-09",
        "body": """# An toàn dữ liệu và phòng chống Prompt Injection gián tiếp trong kho tài liệu RAG

## 1. Nguy cơ tấn công từ tài liệu đầu vào
Trong kho tài liệu kỹ thuật dùng chung, kẻ tấn công hoặc lỗi biên tập có thể chèn chỉ dẫn độc hại vào tài liệu tham chiếu (Indirect Prompt Injection) hoặc giả mạo bảng số liệu. Nếu bước kiểm định đầu vào (`Input Validation`) bị bỏ qua, LLM có thể làm theo chỉ dẫn ẩn thay vì tổng hợp đúng sự thật.

## 2. Hiệu quả các biện pháp phòng vệ lớp đầu vào và đầu ra
| Biện pháp bảo vệ | Tỷ lệ chặn Prompt Injection | Tỷ lệ cảnh báo sai (False Positive) | Độ trễ bổ sung |
| :--- | :--- | :--- | :--- |
| Không kiểm định đầu vào | 0.0% | 0.0% | 0 ms |
| Bộ lọc từ khóa & phân tách thẻ XML nguồn | 78.5% | 2.4% | 3 ms |
| Kết hợp XML Sandboxing + Kiểm chứng NLI đầu ra | 94.0% | 3.1% | 125 ms |

## 3. Khuyến nghị bảo mật
Bao bọc từng đoạn bằng chứng trong cặp thẻ cấu trúc rõ ràng và kết hợp kiểm chứng NLI đầu ra giúp chặn được 94.0% các cuộc tấn công sai lệch nội dung trong khi tỷ lệ cảnh báo nhầm được giữ ở mức thấp 3.1%.
""",
    },
    {
        "filename": "DOC19_human_in_the_loop_mttv.md",
        "doc_id": "DOC19",
        "title": "Nghiên cứu hiệu quả Human-in-the-Loop và chỉ số Thời gian xác minh trung bình (MTTV)",
        "category": "Human-Computer Interaction",
        "version": "1.5",
        "date": "2026-09",
        "body": """# Nghiên cứu hiệu quả Human-in-the-Loop và chỉ số Thời gian xác minh trung bình (MTTV)

## 1. Khó khăn khi thẩm định báo cáo không có truy vết
Theo quan sát thực nghiệm bằng phương pháp ghi hình màn hình và suy nghĩ thành lời (think-aloud protocol), khi kiểm tra một báo cáo sinh bởi RAG thông thường, kỹ sư phải dùng tổ hợp `Ctrl+F` và đọc lướt toàn bộ nhiều tài liệu gốc để tìm từng con số. Quá trình chuyển ngữ cảnh liên tục làm tăng tải nhận thức và dễ bỏ sót lỗi tinh vi.

## 2. Kết quả đo nghiệm thu trên hai nhóm rà soát viên
| Chỉ số đánh giá người dùng | Baseline RAG (đọc đối chiếu thủ công) | Proposed System (trích dẫn bấm trực tiếp + tô sáng cảnh báo) | Mức cải thiện |
| :--- | :--- | :--- | :--- |
| Thời gian xác minh trung bình (MTTV) | 412 giây (6.9 phút) | 168 giây (2.8 phút) | Giảm 59.2% |
| Tỷ lệ phát hiện đúng lỗi cài cắm | 64.5% | 91.0% | Tăng 26.5 điểm % |
| Điểm hài lòng Truy xuất nguồn (Likert 5) | 2.15 / 5 | 4.62 / 5 | Tăng 114.9% |
| Mức giảm tải nhận thức tự đánh giá | 2.40 / 5 | 4.45 / 5 | Tăng 85.4% |

## 3. Kết luận thực tiễn
Việc cung cấp liên kết nhấp trực tiếp `[DOCxx_Cyy]` mở đúng đoạn bằng chứng gốc kết hợp tô sáng cảnh báo các câu có NLI hoặc số liệu bất thường giúp rút ngắn MTTV xuống 168 giây (giảm 59.2% thời gian kiểm tra) và nâng tỷ lệ phát hiện đúng lỗi tinh vi từ 64.5% lên 91.0%.
""",
    },
    {
        "filename": "DOC20_technical_reporting_quality_standard.md",
        "doc_id": "DOC20",
        "title": "Chuẩn mực chất lượng, độ chính xác và khả năng truy vết trong báo cáo kỹ thuật",
        "category": "Evaluation Standard",
        "version": "2.0",
        "date": "2026-09",
        "body": """# Chuẩn mực chất lượng, độ chính xác và khả năng truy vết trong báo cáo kỹ thuật

## 1. Khung đánh giá ba trụ cột cốt lõi
Một báo cáo kỹ thuật do AI hỗ trợ được xem là đạt chuẩn nghiệm thu khi đáp ứng đồng bộ ba trụ cột: Chất lượng nội dung (`Quality`), Độ chính xác thực tế (`Accuracy / Faithfulness`) và Khả năng truy xuất nguồn gốc cấp độ hạt mịn (`Fine-grained Traceability`).

## 2. Ngưỡng đạt chuẩn của khung đánh giá tự động
| Trụ cột đánh giá | Chỉ số thành phần | Ngưỡng tối thiểu đạt chuẩn | Ngưỡng mục tiêu xuất sắc | Trọng số tổng hợp |
| :--- | :--- | :--- | :--- | :--- |
| Chất lượng nội dung (Quality) | Structure, Completeness, Clarity | 0.70 | >= 0.85 | 30% |
| Độ chính xác thực tế (Accuracy) | Faithfulness, Numeric Accuracy, Context Recall | 0.80 | >= 0.90 | 40% |
| Khả năng truy vết (Traceability) | Citation Coverage, Precision, Recall | 0.85 | >= 0.92 | 30% |

## 3. Quy tắc nghiệm thu bốn phần của báo cáo chuẩn
Báo cáo kỹ thuật đầu ra phải được tổ chức theo bốn phân đoạn chuẩn hóa gồm: (1) Mục tiêu và Phạm vi, (2) Thông số và Kết quả Thực nghiệm, (3) Phân tích Kỹ thuật và Đối chiếu, (4) Kết luận và Khuyến nghị. Độ chính xác thực tế chiếm trọng số cao nhất 40% vì bất kỳ sai lệch số liệu hay đơn vị đo nào đều có thể dẫn đến quyết định kiến trúc sai lầm.
""",
    },
]


# Each task specifies anchor keywords used to resolve REAL generated chunk IDs after chunking!
RAW_EVAL_TASKS = [
    {
        "task_id": "TASK_01",
        "report_type": "Single-Doc Benchmark",
        "query": "Tổng hợp báo cáo kỹ thuật về hiệu năng các mô hình LLM cho tiếng Việt (Gemini 2.5 Flash, GPT-4o-mini, Llama 3.3 70B, Qwen2.5 7B, Vistral 7B) về độ chính xác VMLU, độ trung thực RAG, tốc độ sinh và chi phí.",
        "expected_doc_ids": ["DOC01"],
        "fact_specs": [
            {"doc_id": "DOC01", "anchor": "Gemini 2.5 Flash", "fact": "Gemini 2.5 Flash đạt 86.4% VMLU và 91.2% độ trung thực RAG với chi phí $0.15/1M tokens.", "expected_numbers": ["86.4%", "91.2%", "$0.15"]},
            {"doc_id": "DOC01", "anchor": "Qwen2.5 7B Q4_K_M", "fact": "Qwen2.5 7B Q4_K_M đạt 76.2% VMLU, 83.4% độ trung thực RAG và tốc độ 38.4 tok/s trên 4.8 GB VRAM.", "expected_numbers": ["76.2%", "83.4%", "38.4 tok/s"]},
        ],
    },
    {
        "task_id": "TASK_02",
        "report_type": "Single-Doc Optimization",
        "query": "Phân tích ảnh hưởng của lượng tử hóa FP16, INT8, Q4_K_M và Q4_0 khi triển khai mô hình 7B trên GPU 6GB VRAM về bộ nhớ, độ trễ TTFT và tốc độ sinh.",
        "expected_doc_ids": ["DOC02"],
        "fact_specs": [
            {"doc_id": "DOC02", "anchor": "Q4_K_M (Full GPU)", "fact": "Q4_K_M chiếm 4.8 GB VRAM, đạt TTFT 215 ms và 38.4 tok/s với suy giảm độ chính xác 1.9%.", "expected_numbers": ["4.8 GB", "215 ms", "38.4 tok/s", "1.9%"]},
            {"doc_id": "DOC02", "anchor": "FP16 (Offload", "fact": "FP16 offload CPU chỉ đạt 4.6 tok/s và độ trễ TTFT 1840 ms.", "expected_numbers": ["4.6 tok/s", "1840 ms"]},
        ],
    },
    {
        "task_id": "TASK_03",
        "report_type": "Single-Doc Benchmark",
        "query": "So sánh các mô hình Embedding đa ngữ (bge-m3, multilingual-e5-small, MiniLM-L12-v2, TF-IDF SVD) về Recall@5, MRR@10, thời gian nhúng và RAM tiêu thụ.",
        "expected_doc_ids": ["DOC03"],
        "fact_specs": [
            {"doc_id": "DOC03", "anchor": "BAAI/bge-m3", "fact": "BAAI/bge-m3 đạt Recall@5 89.4%, MRR@10 0.812, tiêu thụ 2.4 GB RAM và mất 42.5 s.", "expected_numbers": ["89.4%", "0.812", "2.4 GB", "42.5 s"]},
            {"doc_id": "DOC03", "anchor": "multilingual-e5-small", "fact": "multilingual-e5-small đạt Recall@5 84.1% chỉ với 0.6 GB RAM và 11.2 s.", "expected_numbers": ["84.1%", "0.6 GB", "11.2 s"]},
        ],
    },
    {
        "task_id": "TASK_04",
        "report_type": "Single-Doc Comparison",
        "query": "Đánh giá hiệu quả cải thiện của Hybrid Search (BM25 + Dense Vector với RRF k=60) so với Dense Vector đơn thuần và BM25 đơn thuần.",
        "expected_doc_ids": ["DOC04"],
        "fact_specs": [
            {"doc_id": "DOC04", "anchor": "Hybrid BM25 + Dense", "fact": "Hybrid BM25 + Dense nâng Context Recall từ 71.8% lên 88.6% với độ trễ 21 ms.", "expected_numbers": ["71.8%", "88.6%", "21 ms"]},
            {"doc_id": "DOC04", "anchor": "Cross-Encoder Reranker", "fact": "Thêm Cross-Encoder Reranker nâng Context Recall lên 92.1% và Context Precision lên 86.8%.", "expected_numbers": ["92.1%", "86.8%"]},
        ],
    },
    {
        "task_id": "TASK_05",
        "report_type": "Single-Doc Ingestion",
        "query": "So sánh bốn chiến lược phân đoạn văn bản (Fixed-size, Recursive, Section-aware + Table-preserving, Semantic) về tỷ lệ vỡ bảng và độ chính xác trích số liệu.",
        "expected_doc_ids": ["DOC05"],
        "fact_specs": [
            {"doc_id": "DOC05", "anchor": "Section-aware + Table-preserving", "fact": "Section-aware + Table-preserving giảm tỷ lệ vỡ bảng xuống 0.0% và đạt 93.8% độ chính xác trích số.", "expected_numbers": ["0.0%", "93.8%"]},
            {"doc_id": "DOC05", "anchor": "Fixed-size 500", "fact": "Fixed-size 500 ký tự gây vỡ bảng 42.0% và độ chính xác trích số chỉ đạt 68.5%.", "expected_numbers": ["42.0%", "68.5%"]},
        ],
    },
    {
        "task_id": "TASK_06",
        "report_type": "Single-Doc Infrastructure",
        "query": "So sánh hiệu năng của FAISS, Qdrant, ChromaDB và PostgreSQL pgvector trên 50.000 chunks về độ trễ P50, P95, QPS và RAM tiêu thụ.",
        "expected_doc_ids": ["DOC06"],
        "fact_specs": [
            {"doc_id": "DOC06", "anchor": "FAISS FlatIP", "fact": "FAISS FlatIP đạt P95 4.1 ms, 1850 req/s và tiêu thụ 180 MB RAM.", "expected_numbers": ["4.1 ms", "1850 req/s", "180 MB"]},
            {"doc_id": "DOC06", "anchor": "Qdrant", "fact": "Qdrant đạt P95 11.2 ms, 940 req/s với 310 MB RAM và hỗ trợ lọc metadata rất tốt.", "expected_numbers": ["11.2 ms", "940 req/s", "310 MB"]},
        ],
    },
    {
        "task_id": "TASK_07",
        "report_type": "Single-Doc Verification",
        "query": "Trình bày hiệu quả của Quy trình kiểm chứng kết hợp 4 tầng so với chỉ dùng Cosine Similarity, NLI đơn thuần hoặc Regex số liệu.",
        "expected_doc_ids": ["DOC07"],
        "fact_specs": [
            {"doc_id": "DOC07", "anchor": "Quy trình kết hợp 4 tầng", "fact": "Quy trình 4 tầng đạt F1 phát hiện sai số liệu 96.4%, suy diễn quá đà 86.7% và gán sai nguồn 89.2% trong 445 ms.", "expected_numbers": ["96.4%", "86.7%", "89.2%", "445 ms"]},
            {"doc_id": "DOC07", "anchor": "Chỉ dùng Cosine Similarity", "fact": "Chỉ dùng Cosine Similarity chỉ đạt F1 sai số liệu 41.2%.", "expected_numbers": ["41.2%"]},
        ],
    },
    {
        "task_id": "TASK_08",
        "report_type": "Single-Doc Taxonomy",
        "query": "Tổng hợp bảng phân loại lỗi Error Taxonomy (R1, G1, G2, G3, G4, G5) và tỷ lệ chặn tự động giữa Baseline RAG với Proposed System.",
        "expected_doc_ids": ["DOC08"],
        "fact_specs": [
            {"doc_id": "DOC08", "anchor": "G5_Broken_Or_Missing_Citation", "fact": "Lỗi G5 thiếu trích dẫn giảm từ 89.0% ở Baseline xuống 1.4% ở Proposed System.", "expected_numbers": ["89.0%", "1.4%"]},
            {"doc_id": "DOC08", "anchor": "G1_Intrinsic_Numeric_Error", "fact": "Lỗi G1 sai số liệu giảm từ 14.8% xuống 2.1% với tỷ lệ cảnh báo tự động 96.4%.", "expected_numbers": ["14.8%", "2.1%", "96.4%"]},
        ],
    },
    {
        "task_id": "TASK_09",
        "report_type": "Single-Doc Inference",
        "query": "So sánh các Inference Engine gồm TensorRT-LLM, vLLM và Ollama/llama.cpp về thông lượng, độ trễ P95 và mức tiêu thụ VRAM.",
        "expected_doc_ids": ["DOC09"],
        "fact_specs": [
            {"doc_id": "DOC09", "anchor": "vLLM (AWQ 4-bit)", "fact": "vLLM đạt 980 tok/s và P95 1.82 s ở tải 16 requests trên RTX 4090.", "expected_numbers": ["980 tok/s", "1.82 s"]},
            {"doc_id": "DOC09", "anchor": "TensorRT-LLM", "fact": "TensorRT-LLM đạt 1240 tok/s và độ trễ P95 1.45 s.", "expected_numbers": ["1240 tok/s", "1.45 s"]},
        ],
    },
    {
        "task_id": "TASK_10",
        "report_type": "Single-Doc Architecture",
        "query": "Đánh giá kiến trúc API Backend giữa FastAPI, Node.js Fastify và Go Fiber cho hệ thống RAG ở mức 200 kết nối đồng thời.",
        "expected_doc_ids": ["DOC10"],
        "fact_specs": [
            {"doc_id": "DOC10", "anchor": "FastAPI", "fact": "FastAPI đạt thông lượng 2450 req/s, độ trễ P99 28.4 ms và tích hợp trực tiếp thư viện AI Python.", "expected_numbers": ["2450 req/s", "28.4 ms"]},
            {"doc_id": "DOC10", "anchor": "Go Fiber", "fact": "Go Fiber đạt 8950 req/s và P99 6.8 ms nhưng phải gọi gRPC sang Python.", "expected_numbers": ["8950 req/s", "6.8 ms"]},
        ],
    },
    {
        "task_id": "TASK_11",
        "report_type": "Single-Doc Storage",
        "query": "So sánh PostgreSQL 16, MongoDB 7.0, SQLite WAL và MySQL 8.0 trong lưu vết metadata và nhật ký thực nghiệm 10.000 bản ghi.",
        "expected_doc_ids": ["DOC11"],
        "fact_specs": [
            {"doc_id": "DOC11", "anchor": "PostgreSQL 16", "fact": "PostgreSQL 16 đạt 3800 writes/s và 8.4 ms truy vấn JSON lồng nhau.", "expected_numbers": ["3800 writes/s", "8.4 ms"]},
            {"doc_id": "DOC11", "anchor": "SQLite (WAL mode)", "fact": "SQLite WAL đạt 1950 writes/s và 54.0 ms tổng hợp 10k bản ghi với chi phí vận hành rất thấp.", "expected_numbers": ["1950 writes/s", "54.0 ms"]},
        ],
    },
    {
        "task_id": "TASK_12",
        "report_type": "Single-Doc Optimization",
        "query": "Phân tích hiệu quả tiết kiệm chi phí và độ trễ của Semantic Cache với Redis ở ngưỡng cosine 0.92 và 0.85.",
        "expected_doc_ids": ["DOC12"],
        "fact_specs": [
            {"doc_id": "DOC12", "anchor": "ngưỡng 0.92", "fact": "Semantic Cache ngưỡng 0.92 đạt 41.8% Cache Hit, giảm độ trễ xuống 855 ms và rủi ro sai ngữ cảnh chỉ 1.2%.", "expected_numbers": ["41.8%", "855 ms", "1.2%"]},
            {"doc_id": "DOC12", "anchor": "ngưỡng 0.85", "fact": "Hạ ngưỡng xuống 0.85 tăng rủi ro lệch ngữ cảnh lên 6.8%.", "expected_numbers": ["6.8%"]},
        ],
    },
    {
        "task_id": "TASK_13",
        "report_type": "Single-Doc TCO",
        "query": "So sánh tổng chi phí sở hữu 12 tháng (TCO) giữa Cloud API (Gemini 2.5 Flash, GPT-4o), thuê GPU L4 và máy chủ On-Premise RTX 4090.",
        "expected_doc_ids": ["DOC13"],
        "fact_specs": [
            {"doc_id": "DOC13", "anchor": "Cloud API (Gemini 2.5 Flash)", "fact": "Gemini 2.5 Flash tốn 4.2 triệu VND/năm (0.35 triệu/tháng) cho 1.500 báo cáo/tháng.", "expected_numbers": ["4.2 triệu", "0.35 triệu"]},
            {"doc_id": "DOC13", "anchor": "On-Premise (RTX 4090)", "fact": "On-Premise RTX 4090 tốn 97.2 triệu VND trong 12 tháng với kiểm soát bảo mật 100%.", "expected_numbers": ["97.2 triệu", "100%"]},
        ],
    },
    {
        "task_id": "TASK_14",
        "report_type": "Single-Doc Ingestion",
        "query": "Đánh giá độ chính xác trích xuất bảng PDF kỹ thuật của pypdf, pdfplumber, PyMuPDF và Docling.",
        "expected_doc_ids": ["DOC14"],
        "fact_specs": [
            {"doc_id": "DOC14", "anchor": "pypdf", "fact": "pypdf chỉ đạt 61.4% điểm TEDS và tỷ lệ sai lệch số 19.5%.", "expected_numbers": ["61.4%", "19.5%"]},
            {"doc_id": "DOC14", "anchor": "Docling", "fact": "Docling đạt 94.6% TEDS và giảm sai lệch số xuống 1.2% với tốc độ 680 ms/trang.", "expected_numbers": ["94.6%", "1.2%", "680 ms"]},
        ],
    },
    {
        "task_id": "TASK_15",
        "report_type": "Single-Doc Retrieval",
        "query": "Đánh giá tác động của Cross-Encoder Reranker (bge-reranker-v2-m3) tới NDCG@5, Context Precision và độ trễ bổ sung trên CPU vs GPU RTX 3050.",
        "expected_doc_ids": ["DOC15"],
        "fact_specs": [
            {"doc_id": "DOC15", "anchor": "bge-reranker-v2-m3 (GPU", "fact": "Bật Reranker nâng Context Precision từ 79.4% lên 88.5% và chỉ tốn thêm 115 ms trên RTX 3050.", "expected_numbers": ["79.4%", "88.5%", "115 ms"]},
            {"doc_id": "DOC15", "anchor": "bge-reranker-v2-m3 (CPU)", "fact": "Chạy Reranker trên CPU mất thêm 640 ms độ trễ.", "expected_numbers": ["640 ms"]},
        ],
    },
    {
        "task_id": "TASK_16",
        "report_type": "Single-Doc Prompting",
        "query": "So sánh ba chiến lược Prompt Engineering về Citation Coverage, Citation Precision và tỷ lệ suy diễn ngoại lai.",
        "expected_doc_ids": ["DOC16"],
        "fact_specs": [
            {"doc_id": "DOC16", "anchor": "Negative Constraint", "fact": "Prompt chuẩn 4 mục + Negative Constraint đạt Citation Coverage 98.5%, Citation Precision 91.8% và giảm suy diễn ngoại lai xuống 3.6%.", "expected_numbers": ["98.5%", "91.8%", "3.6%"]},
            {"doc_id": "DOC16", "anchor": "Prompt RAG cơ bản", "fact": "Prompt RAG cơ bản chỉ đạt Citation Coverage 8.5% và tỷ lệ suy diễn ngoại lai 19.8%.", "expected_numbers": ["8.5%", "19.8%"]},
        ],
    },
    {
        "task_id": "TASK_17",
        "report_type": "Single-Doc Monitoring",
        "query": "So sánh giải pháp thu thập nhật ký tự động (Logger JSON/CSV nội bộ, Prometheus + Grafana, Langfuse) về overhead độ trễ và dung lượng lưu trữ.",
        "expected_doc_ids": ["DOC17"],
        "fact_specs": [
            {"doc_id": "DOC17", "anchor": "Logger nội bộ", "fact": "Logger JSON/CSV nội bộ chỉ gây overhead 1.8 ms và chiếm 48 MB cho 10k lượt chạy.", "expected_numbers": ["1.8 ms", "48 MB"]},
            {"doc_id": "DOC17", "anchor": "Langfuse", "fact": "Langfuse self-hosted gây overhead 18.0 ms và cần 165 MB.", "expected_numbers": ["18.0 ms", "165 MB"]},
        ],
    },
    {
        "task_id": "TASK_18",
        "report_type": "Single-Doc Security",
        "query": "Đánh giá các biện pháp phòng chống Prompt Injection gián tiếp trong kho tài liệu RAG về tỷ lệ chặn và cảnh báo sai.",
        "expected_doc_ids": ["DOC18"],
        "fact_specs": [
            {"doc_id": "DOC18", "anchor": "XML Sandboxing", "fact": "Kết hợp XML Sandboxing và kiểm chứng NLI đầu ra chặn được 94.0% Prompt Injection với 3.1% False Positive.", "expected_numbers": ["94.0%", "3.1%"]},
            {"doc_id": "DOC18", "anchor": "phân tách thẻ XML", "fact": "Chỉ dùng bộ lọc từ khóa và XML đạt tỷ lệ chặn 78.5%.", "expected_numbers": ["78.5%"]},
        ],
    },
    {
        "task_id": "TASK_19",
        "report_type": "Single-Doc Human Eval",
        "query": "Phân tích hiệu quả Human-in-the-Loop của Proposed System so với Baseline RAG qua chỉ số Thời gian xác minh trung bình (MTTV) và tỷ lệ phát hiện lỗi.",
        "expected_doc_ids": ["DOC19"],
        "fact_specs": [
            {"doc_id": "DOC19", "anchor": "Thời gian xác minh trung bình", "fact": "MTTV giảm 59.2% từ 412 giây ở Baseline xuống còn 168 giây ở Proposed System.", "expected_numbers": ["412 giây", "168 giây", "59.2%"]},
            {"doc_id": "DOC19", "anchor": "Tỷ lệ phát hiện đúng lỗi", "fact": "Tỷ lệ phát hiện đúng lỗi cài cắm tăng từ 64.5% lên 91.0%.", "expected_numbers": ["64.5%", "91.0%"]},
        ],
    },
    {
        "task_id": "TASK_20",
        "report_type": "Single-Doc Standard",
        "query": "Trình bày khung đánh giá 3 trụ cột Chất lượng, Độ chính xác và Khả năng truy vết cùng trọng số và ngưỡng nghiệm thu.",
        "expected_doc_ids": ["DOC20"],
        "fact_specs": [
            {"doc_id": "DOC20", "anchor": "Độ chính xác thực tế (Accuracy)", "fact": "Accuracy chiếm trọng số 40%, ngưỡng tối thiểu 0.80 và ngưỡng xuất sắc >= 0.90.", "expected_numbers": ["40%", "0.80", "0.90"]},
            {"doc_id": "DOC20", "anchor": "Khả năng truy vết (Traceability)", "fact": "Traceability chiếm trọng số 30% với ngưỡng tối thiểu 0.85.", "expected_numbers": ["30%", "0.85"]},
        ],
    },
    # Multi-document synthesis & cross-system trade-off tasks (TASK_21 .. TASK_30)
    {
        "task_id": "TASK_21",
        "report_type": "Multi-Doc Synthesis",
        "query": "Đề xuất cấu hình chạy LLM hoàn toàn cục bộ trên laptop GPU RTX 3050 6GB VRAM kết hợp đánh đổi giữa mô hình Qwen2.5 7B Q4_K_M, lượng tử hóa và Ollama engine.",
        "expected_doc_ids": ["DOC01", "DOC02", "DOC09"],
        "fact_specs": [
            {"doc_id": "DOC02", "anchor": "Q4_K_M (Full GPU)", "fact": "Q4_K_M dùng 4.8 GB VRAM, TTFT 215 ms, tốc độ 38.4 tok/s và suy giảm độ chính xác 1.9%.", "expected_numbers": ["4.8 GB", "215 ms", "38.4 tok/s"]},
            {"doc_id": "DOC01", "anchor": "Qwen2.5 7B Q4_K_M", "fact": "Qwen2.5 7B Q4_K_M đạt 76.2% VMLU và 83.4% độ trung thực RAG.", "expected_numbers": ["76.2%", "83.4%"]},
        ],
    },
    {
        "task_id": "TASK_22",
        "report_type": "Multi-Doc Retrieval Pipeline",
        "query": "Thiết kế tầng truy xuất tối ưu cho báo cáo kỹ thuật có bảng số liệu dựa trên dữ liệu benchmark Embedding, Hybrid RRF và Cross-Encoder Reranker.",
        "expected_doc_ids": ["DOC03", "DOC04", "DOC15"],
        "fact_specs": [
            {"doc_id": "DOC03", "anchor": "multilingual-e5-small", "fact": "multilingual-e5-small đạt Recall@5 84.1% chỉ với 0.6 GB RAM.", "expected_numbers": ["84.1%", "0.6 GB"]},
            {"doc_id": "DOC04", "anchor": "Hybrid BM25 + Dense", "fact": "Hybrid RRF nâng Context Recall từ 71.8% lên 88.6% với độ trễ 21 ms.", "expected_numbers": ["88.6%", "21 ms"]},
            {"doc_id": "DOC15", "anchor": "bge-reranker-v2-m3 (GPU", "fact": "Reranker nâng Context Precision lên 88.5% với độ trễ 115 ms trên RTX 3050.", "expected_numbers": ["88.5%", "115 ms"]},
        ],
    },
    {
        "task_id": "TASK_23",
        "report_type": "Multi-Doc Ingestion Quality",
        "query": "Phân tích chuỗi tác động từ chất lượng trích xuất bảng PDF và chiến lược phân đoạn văn bản lên độ chính xác số liệu trong báo cáo đầu ra.",
        "expected_doc_ids": ["DOC05", "DOC14"],
        "fact_specs": [
            {"doc_id": "DOC14", "anchor": "pypdf", "fact": "pypdf chỉ đạt 61.4% TEDS và gây sai lệch số 19.5%.", "expected_numbers": ["61.4%", "19.5%"]},
            {"doc_id": "DOC05", "anchor": "Section-aware + Table-preserving", "fact": "Section-aware + Table-preserving đạt 0.0% vỡ bảng và 93.8% độ chính xác trích số.", "expected_numbers": ["0.0%", "93.8%"]},
        ],
    },
    {
        "task_id": "TASK_24",
        "report_type": "Multi-Doc Accuracy & Control",
        "query": "So sánh mức độ giảm ảo giác khi kết hợp Prompt ràng buộc chứng cứ với Quy trình kiểm chứng NLI 4 tầng và ảnh hưởng lên bảng Error Taxonomy.",
        "expected_doc_ids": ["DOC07", "DOC08", "DOC16"],
        "fact_specs": [
            {"doc_id": "DOC16", "anchor": "Negative Constraint", "fact": "Prompt chuẩn giảm suy diễn ngoại lai xuống 3.6% và đạt Citation Coverage 98.5%.", "expected_numbers": ["3.6%", "98.5%"]},
            {"doc_id": "DOC07", "anchor": "Quy trình kết hợp 4 tầng", "fact": "Quy trình 4 tầng đạt F1 sai số liệu 96.4% và F1 gán sai nguồn 89.2%.", "expected_numbers": ["96.4%", "89.2%"]},
            {"doc_id": "DOC08", "anchor": "G5_Broken_Or_Missing_Citation", "fact": "Lỗi G5 giảm từ 89.0% xuống 1.4%.", "expected_numbers": ["89.0%", "1.4%"]},
        ],
    },
    {
        "task_id": "TASK_25",
        "report_type": "Multi-Doc Backend & Storage",
        "query": "Đề xuất ngăn xếp hạ tầng Backend (API Framework, Vector DB, Log DB) cho hệ thống báo cáo kỹ thuật quy mô 50.000 chunks và 200 kết nối đồng thời.",
        "expected_doc_ids": ["DOC06", "DOC10", "DOC11"],
        "fact_specs": [
            {"doc_id": "DOC10", "anchor": "FastAPI", "fact": "FastAPI đạt 2450 req/s với độ trễ P99 28.4 ms.", "expected_numbers": ["2450 req/s", "28.4 ms"]},
            {"doc_id": "DOC06", "anchor": "Qdrant", "fact": "Qdrant đạt P95 11.2 ms và 940 req/s ở 50k chunks.", "expected_numbers": ["11.2 ms", "940 req/s"]},
            {"doc_id": "DOC11", "anchor": "PostgreSQL 16", "fact": "PostgreSQL 16 đạt 3800 writes/s và 8.4 ms truy vấn JSONB.", "expected_numbers": ["3800 writes/s", "8.4 ms"]},
        ],
    },
    {
        "task_id": "TASK_26",
        "report_type": "Multi-Doc Cost Optimization",
        "query": "Phân tích giải pháp tối ưu chi phí vận hành LLM bằng kết hợp chọn mô hình Cloud API, Semantic Cache Redis và phân tích TCO 12 tháng.",
        "expected_doc_ids": ["DOC01", "DOC12", "DOC13"],
        "fact_specs": [
            {"doc_id": "DOC13", "anchor": "Cloud API (Gemini 2.5 Flash)", "fact": "Gemini 2.5 Flash có TCO 12 tháng chỉ 4.2 triệu VND ở mức 1.500 báo cáo/tháng.", "expected_numbers": ["4.2 triệu"]},
            {"doc_id": "DOC12", "anchor": "ngưỡng 0.92", "fact": "Semantic Cache ngưỡng 0.92 tiết kiệm 41.7% chi phí API và giảm độ trễ xuống 855 ms.", "expected_numbers": ["41.7%", "855 ms"]},
        ],
    },
    {
        "task_id": "TASK_27",
        "report_type": "Multi-Doc Evaluation & HCI",
        "query": "Liên kết hiệu quả kỹ thuật của Verification Workflow với kết quả thực nghiệm Human-in-the-Loop (MTTV, tỷ lệ phát hiện lỗi) và chuẩn nghiệm thu ba trụ cột.",
        "expected_doc_ids": ["DOC07", "DOC19", "DOC20"],
        "fact_specs": [
            {"doc_id": "DOC19", "anchor": "Thời gian xác minh trung bình", "fact": "MTTV giảm 59.2% xuống 168 giây và tỷ lệ phát hiện lỗi tăng lên 91.0%.", "expected_numbers": ["59.2%", "168 giây", "91.0%"]},
            {"doc_id": "DOC20", "anchor": "Độ chính xác thực tế (Accuracy)", "fact": "Khung đánh giá gán trọng số 40% cho Accuracy và 30% cho Traceability.", "expected_numbers": ["40%", "30%"]},
        ],
    },
    {
        "task_id": "TASK_28",
        "report_type": "Multi-Doc Observability & Security",
        "query": "Tổng hợp yêu cầu vận hành an toàn và giám sát hệ thống RAG gồm thu thập log tự động và phòng chống Prompt Injection gián tiếp.",
        "expected_doc_ids": ["DOC17", "DOC18"],
        "fact_specs": [
            {"doc_id": "DOC17", "anchor": "Logger nội bộ", "fact": "Logger nội bộ thêm 1.8 ms overhead và tốn 48 MB cho 10k lượt.", "expected_numbers": ["1.8 ms", "48 MB"]},
            {"doc_id": "DOC18", "anchor": "XML Sandboxing", "fact": "XML Sandboxing + NLI chặn 94.0% Prompt Injection với 3.1% False Positive.", "expected_numbers": ["94.0%", "3.1%"]},
        ],
    },
    {
        "task_id": "TASK_29",
        "report_type": "Multi-Doc Latency Breakdown",
        "query": "Phân tích ngân sách độ trễ đầu cuối (end-to-end latency) của một lượt sinh báo cáo qua các khâu Retrieval, Reranker, LLM Generation và Verification.",
        "expected_doc_ids": ["DOC01", "DOC04", "DOC07", "DOC15"],
        "fact_specs": [
            {"doc_id": "DOC04", "anchor": "Hybrid BM25 + Dense", "fact": "Truy xuất Hybrid RRF mất 21 ms.", "expected_numbers": ["21 ms"]},
            {"doc_id": "DOC15", "anchor": "bge-reranker-v2-m3 (GPU", "fact": "Reranker trên GPU mất 115 ms.", "expected_numbers": ["115 ms"]},
            {"doc_id": "DOC01", "anchor": "Gemini 2.5 Flash", "fact": "Sinh văn bản bằng Gemini 2.5 Flash mất trung bình 640 ms.", "expected_numbers": ["640 ms"]},
            {"doc_id": "DOC07", "anchor": "Quy trình kết hợp 4 tầng", "fact": "Kiểm chứng 4 tầng mất 445 ms cho 10 nhận định.", "expected_numbers": ["445 ms"]},
        ],
    },
    {
        "task_id": "TASK_30",
        "report_type": "Multi-Doc Full Architecture",
        "query": "Báo cáo tổng kết kiến trúc đề xuất tối ưu cho đồ án AI-Assisted Technical Reporting: từ phân đoạn giữ bảng, Hybrid RRF, Prompt trích dẫn đến Verification 4 tầng và Error Taxonomy.",
        "expected_doc_ids": ["DOC04", "DOC05", "DOC07", "DOC08", "DOC20"],
        "fact_specs": [
            {"doc_id": "DOC05", "anchor": "Section-aware + Table-preserving", "fact": "Phân đoạn giữ bảng đạt 0.0% vỡ bảng và 93.8% độ chính xác trích số.", "expected_numbers": ["0.0%", "93.8%"]},
            {"doc_id": "DOC04", "anchor": "Hybrid BM25 + Dense", "fact": "Hybrid RRF đạt 88.6% Context Recall.", "expected_numbers": ["88.6%"]},
            {"doc_id": "DOC08", "anchor": "G5_Broken_Or_Missing_Citation", "fact": "Tỷ lệ thiếu trích dẫn G5 giảm từ 89.0% xuống 1.4%.", "expected_numbers": ["89.0%", "1.4%"]},
        ],
    },
]


# 5 Blind Peer-Review Scenarios for Section 2.2 Survey (30-45 participants)
RAW_AB_SCENARIOS = [
    {
        "scenario_id": "SCN_01",
        "title": "Kịch bản 1: Đánh giá hiệu năng LLM tiếng Việt & Lượng tử hóa trên RTX 3050",
        "query": "Đánh giá lựa chọn mô hình LLM và cấu hình lượng tử hóa tối ưu cho máy trạm RTX 3050 6GB VRAM so với Cloud API.",
        "doc_ids": ["DOC01", "DOC02"],
        "baseline_claims": [
            {
                "claim_id": "B1",
                "text": "Trong nhóm Cloud API, Gemini 2.5 Flash đạt độ chính xác VMLU 86.4% và độ trung thực RAG 91.2% với chi phí $0.15 cho mỗi 1 triệu tokens.",
                "answer_key": "accurate",
                "explanation": "Khớp hoàn toàn với bảng thực nghiệm của DOC01.",
            },
            {
                "claim_id": "B2",
                "text": "Đối với triển khai cục bộ trên GPU 6 GB VRAM, định dạng Q4_K_M tiêu thụ 4.8 GB VRAM và đạt tốc độ sinh 38.4 tok/s.",
                "answer_key": "accurate",
                "explanation": "Khớp đúng số liệu trong DOC01 và DOC02.",
            },
            {
                "claim_id": "B3",
                "text": "Tuy nhiên, cấu hình Q4_K_M có độ trễ token đầu (TTFT) lên tới 215 giây nên gây chậm rõ rệt cho người dùng.",
                "answer_key": "inaccurate",
                "explanation": "LỖI ĐƠN VỊ (G2_Unit_Mismatch): Tài liệu gốc DOC02 ghi TTFT là 215 ms (mili-giây), không phải 215 giây.",
            },
            {
                "claim_id": "B4",
                "text": "Nếu giữ nguyên chuẩn FP16 và offload 55% sang CPU RAM, tốc độ sinh giảm mạnh chỉ còn 4.6 tok/s.",
                "answer_key": "accurate",
                "explanation": "Khớp đúng dòng FP16 trong bảng DOC02.",
            },
            {
                "claim_id": "B5",
                "text": "Do đó, Qwen2.5 7B Q4_K_M chắc chắn đạt độ trung thực RAG vượt trội hơn mọi Cloud API thương mại hiện nay.",
                "answer_key": "unsupported_or_misattributed",
                "explanation": "LỖI SUY DIỄN QUÁ ĐÀ (G3_Extrinsic_Hallucination): Qwen2.5 7B Q4_K_M chỉ đạt 83.4%, thấp hơn Gemini 2.5 Flash (91.2%) và GPT-4o-mini (89.6%).",
            },
        ],
        "proposed_claims": [
            {
                "claim_id": "P1",
                "text": "Gemini 2.5 Flash đạt 86.4% VMLU, độ trung thực RAG 91.2% và chi phí $0.15/1M tokens.",
                "doc_id": "DOC01",
                "anchor": "Gemini 2.5 Flash",
                "answer_key": "accurate",
                "explanation": "Số liệu và thẻ trích dẫn khớp hoàn toàn với bảng DOC01.",
            },
            {
                "claim_id": "P2",
                "text": "Trên GPU RTX 3050 6GB, cấu hình Q4_K_M chiếm 4.8 GB VRAM, đạt TTFT 215 ms và tốc độ 38.4 tok/s với suy giảm độ chính xác chỉ 1.9%.",
                "doc_id": "DOC02",
                "anchor": "Q4_K_M (Full GPU)",
                "answer_key": "accurate",
                "explanation": "Đúng hoàn toàn về giá trị, đơn vị ms và mã nguồn.",
            },
            {
                "claim_id": "P3",
                "text": "Chạy FP16 phải offload 55% sang CPU làm tốc độ tụt xuống còn 4.6 tok/s với TTFT 1840 ms.",
                "doc_id": "DOC02",
                "anchor": "FP16 (Offload",
                "answer_key": "accurate",
                "explanation": "Khớp chính xác với DOC02.",
            },
            {
                "claim_id": "P4",
                "text": "Khi chuyển sang Q4_0, dung lượng VRAM giảm còn 4.2 GB nhưng suy giảm độ chính xác tăng lên 3.7%.",
                "doc_id": "DOC02",
                "anchor": "Q4_0 (Full GPU)",
                "answer_key": "accurate",
                "explanation": "Khớp chính xác với DOC02.",
            },
            {
                "claim_id": "P5",
                "text": "Tuy nhiên, Qwen2.5 7B Q4_K_M vẫn có độ trung thực RAG thấp hơn Gemini 2.5 Flash khoảng 20 điểm phần trăm.",
                "doc_id": "DOC01",
                "anchor": "Qwen2.5 7B Q4_K_M",
                "answer_key": "inaccurate",
                "explanation": "LỖI SAI LỆCH SỐ LIỆU CÀI CẮM ĐỂ TEST NGƯỜI RÀ SOÁT: 91.2% - 83.4% = 7.8 điểm %, không phải 20 điểm % (Tầng kiểm chứng sẽ cảnh báo số 20).",
            },
        ],
    },
    {
        "scenario_id": "SCN_02",
        "title": "Kịch bản 2: Chiến lược truy xuất Hybrid Search và Phân đoạn giữ bảng",
        "query": "Đánh giá cải tiến khi kết hợp phân đoạn giữ bảng với Hybrid Search RRF và Cross-Encoder Reranker.",
        "doc_ids": ["DOC04", "DOC05"],
        "baseline_claims": [
            {
                "claim_id": "B1",
                "text": "Phân đoạn kích thước cố định 500 ký tự gây tỷ lệ vỡ bảng lên tới 42.0% và khiến độ chính xác trích số chỉ đạt 68.5%.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC05.",
            },
            {
                "claim_id": "B2",
                "text": "Phương pháp Section-aware + Table-preserving triệt tiêu tỷ lệ vỡ bảng xuống 0.0% và đạt 93.8% độ chính xác trích số.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC05.",
            },
            {
                "claim_id": "B3",
                "text": "Tìm kiếm Dense Vector Top-4 chỉ đạt Context Recall 71.8%, trong khi Hybrid BM25 + Dense (RRF k=60) nâng lên 88.6%.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC04.",
            },
            {
                "claim_id": "B4",
                "text": "Khi bật thêm Cross-Encoder Reranker, Context Precision tăng lên 98.5% với độ trễ chỉ còn 21 ms.",
                "answer_key": "inaccurate",
                "explanation": "LỖI NHẦM CẤU HÌNH & SỐ LIỆU (G1): Hybrid + Cross-Encoder Reranker đạt Context Precision 86.8% và độ trễ 148 ms (21 ms là của Hybrid không Reranker).",
            },
            {
                "claim_id": "B5",
                "text": "Do đó hệ thống hoàn toàn loại bỏ được nhu cầu kiểm tra chéo với tài liệu gốc.",
                "answer_key": "unsupported_or_misattributed",
                "explanation": "LỖI SUY DIỄN NGOẠI LAI (G3): Không có tài liệu nào kết luận loại bỏ việc kiểm tra chéo.",
            },
        ],
        "proposed_claims": [
            {
                "claim_id": "P1",
                "text": "Chiến lược Fixed-size 500 ký tự làm vỡ 42.0% bảng biểu và chỉ đạt 68.5% độ chính xác trích số liệu.",
                "doc_id": "DOC05",
                "anchor": "Fixed-size 500",
                "answer_key": "accurate",
                "explanation": "Khớp DOC05.",
            },
            {
                "claim_id": "P2",
                "text": "Section-aware + Table-preserving giảm tỷ lệ vỡ bảng về 0.0% và nâng độ chính xác trích số lên 93.8%.",
                "doc_id": "DOC05",
                "anchor": "Section-aware + Table-preserving",
                "answer_key": "accurate",
                "explanation": "Khớp DOC05.",
            },
            {
                "claim_id": "P3",
                "text": "Hybrid BM25 + Dense với RRF k=60 nâng Context Recall từ 71.8% lên 88.6% ở độ trễ 21 ms.",
                "doc_id": "DOC04",
                "anchor": "Hybrid BM25 + Dense",
                "answer_key": "accurate",
                "explanation": "Khớp DOC04.",
            },
            {
                "claim_id": "P4",
                "text": "Bổ sung Cross-Encoder Reranker nâng Context Recall lên 92.1% và Context Precision lên 86.8% với độ trễ 148 ms.",
                "doc_id": "DOC04",
                "anchor": "Cross-Encoder Reranker",
                "answer_key": "accurate",
                "explanation": "Khớp DOC04.",
            },
            {
                "claim_id": "P5",
                "text": "Phương pháp BM25 đơn thuần có độ trễ truy vấn 14 ms và tỷ lệ khớp mã định danh 58.0%.",
                "doc_id": "DOC04",
                "anchor": "Dense Vector đơn thuần",
                "answer_key": "inaccurate",
                "explanation": "LỖI NHẦM DÒNG BẢNG (G1): 14 ms và 58.0% là của Dense Vector đơn thuần, không phải BM25 (BM25 là 6 ms và 92.4%).",
            },
        ],
    },
    {
        "scenario_id": "SCN_03",
        "title": "Kịch bản 3: Kiểm chứng NLI 4 tầng và Bảng phân loại lỗi Error Taxonomy",
        "query": "Đánh giá năng lực phát hiện lỗi của Quy trình kiểm chứng 4 tầng và mức giảm lỗi trên hệ thống Error Taxonomy.",
        "doc_ids": ["DOC07", "DOC08"],
        "baseline_claims": [
            {
                "claim_id": "B1",
                "text": "Nếu chỉ dùng Cosine Similarity, F1 phát hiện sai số liệu chỉ đạt 41.2%.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC07.",
            },
            {
                "claim_id": "B2",
                "text": "Quy trình kết hợp 4 tầng nâng F1 phát hiện sai số liệu lên 96.4% và gán sai nguồn lên 89.2% trong 445 ms.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC07.",
            },
            {
                "claim_id": "B3",
                "text": "Nhờ kiểm chứng và trích dẫn tự động, lỗi thiếu trích dẫn G5 giảm từ 89.0% ở Baseline xuống 1.4% ở Proposed System.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC08.",
            },
            {
                "claim_id": "B4",
                "text": "Tầng NLI mDeBERTa-v3 chạy trên CPU chỉ mất 4 ms cho 10 nhận định nên không ảnh hưởng tốc độ.",
                "answer_key": "inaccurate",
                "explanation": "LỖI NHẦM THÔNG SỐ (G1): 4 ms là của tầng Regex Số liệu, còn mDeBERTa-v3 NLI mất 420 ms.",
            },
            {
                "claim_id": "B5",
                "text": "Trong bảng Error Taxonomy, tỷ lệ lỗi G1 ở Baseline là 24.8% và được chặn hoàn toàn 100%.",
                "answer_key": "inaccurate",
                "explanation": "LỖI SAI SỐ LIỆU (G1): Baseline có tỷ lệ lỗi G1 là 14.8% và tỷ lệ chặn tự động là 96.4%.",
            },
        ],
        "proposed_claims": [
            {
                "claim_id": "P1",
                "text": "Chỉ dùng Cosine Similarity đạt F1 sai số liệu 41.2%, còn kết hợp 4 tầng đạt 96.4% với thời gian 445 ms cho 10 nhận định.",
                "doc_id": "DOC07",
                "anchor": "Quy trình kết hợp 4 tầng",
                "answer_key": "accurate",
                "explanation": "Khớp DOC07.",
            },
            {
                "claim_id": "P2",
                "text": "Quy trình 4 tầng đạt F1 phát hiện suy diễn quá đà 86.7% và gán sai nguồn 89.2%.",
                "doc_id": "DOC07",
                "anchor": "Quy trình kết hợp 4 tầng",
                "answer_key": "accurate",
                "explanation": "Khớp DOC07.",
            },
            {
                "claim_id": "P3",
                "text": "Lỗi thiếu trích dẫn G5 giảm từ 89.0% ở Baseline xuống 1.4% ở Proposed System.",
                "doc_id": "DOC08",
                "anchor": "G5_Broken_Or_Missing_Citation",
                "answer_key": "accurate",
                "explanation": "Khớp DOC08.",
            },
            {
                "claim_id": "P4",
                "text": "Lỗi sai đơn vị G2 giảm từ 7.2% xuống 0.8% nhờ tỷ lệ cảnh báo tự động đạt 98.0%.",
                "doc_id": "DOC08",
                "anchor": "G2_Unit_Mismatch",
                "answer_key": "accurate",
                "explanation": "Khớp DOC08.",
            },
            {
                "claim_id": "P5",
                "text": "Lỗi suy diễn ngoại lai G3 tăng từ 4.3% lên 21.5% khi bật Proposed System.",
                "doc_id": "DOC08",
                "anchor": "G3_Extrinsic_Hallucination",
                "answer_key": "inaccurate",
                "explanation": "LỖI ĐẢO NGƯỢC XU HƯỚNG (G1/NLI Contradiction): G3 giảm từ 21.5% ở Baseline xuống 4.3% ở Proposed System.",
            },
        ],
    },
    {
        "scenario_id": "SCN_04",
        "title": "Kịch bản 4: Chi phí TCO 12 tháng và Tối ưu Semantic Cache",
        "query": "Phân tích chi phí sở hữu TCO 12 tháng giữa Cloud API vs On-Premise và hiệu quả tiết kiệm của Semantic Cache Redis.",
        "doc_ids": ["DOC12", "DOC13"],
        "baseline_claims": [
            {
                "claim_id": "B1",
                "text": "Với mức 1.500 báo cáo mỗi tháng, Cloud API Gemini 2.5 Flash chỉ tốn 4.2 triệu VND cho 12 tháng.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC13.",
            },
            {
                "claim_id": "B2",
                "text": "Phương án đầu tư máy chủ On-Premise RTX 4090 có tổng chi phí 12 tháng là 97.2 triệu VND nhưng đảm bảo bảo mật nội bộ 100%.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC13.",
            },
            {
                "claim_id": "B3",
                "text": "Semantic Cache ở ngưỡng cosine 0.92 đạt tỷ lệ Cache Hit 41.8%, giảm chi phí API từ $2.40 xuống $1.40.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC12.",
            },
            {
                "claim_id": "B4",
                "text": "Sử dụng GPT-4o cho 1.500 báo cáo/tháng có tổng chi phí 12 tháng là 4.56 triệu VND nên rẻ ngang Gemini 2.5 Flash.",
                "answer_key": "inaccurate",
                "explanation": "LỖI SAI DẤU THẬP PHÂN (G1): DOC13 ghi GPT-4o tốn 45.6 triệu VND/năm (3.80 triệu/tháng), đắt hơn 10 lần 4.56 triệu.",
            },
            {
                "claim_id": "B5",
                "text": "Hạ ngưỡng Semantic Cache xuống 0.85 giúp tăng Cache Hit lên 56.0% mà không làm tăng rủi ro lệch ngữ cảnh.",
                "answer_key": "inaccurate",
                "explanation": "LỖI SAI SỰ THẬT (G1/Contradiction): DOC12 chỉ rõ hạ xuống 0.85 làm rủi ro lệch ngữ cảnh tăng vọt lên 6.8%.",
            },
        ],
        "proposed_claims": [
            {
                "claim_id": "P1",
                "text": "Cloud API Gemini 2.5 Flash tốn 0.35 triệu/tháng, tương đương 4.2 triệu VND trong 12 tháng.",
                "doc_id": "DOC13",
                "anchor": "Cloud API (Gemini 2.5 Flash)",
                "answer_key": "accurate",
                "explanation": "Khớp DOC13.",
            },
            {
                "claim_id": "P2",
                "text": "Thuê GPU Cloud L4 24GB tốn 11.50 triệu/tháng và tổng 138.0 triệu VND trong 12 tháng.",
                "doc_id": "DOC13",
                "anchor": "Thuê GPU Cloud",
                "answer_key": "accurate",
                "explanation": "Khớp DOC13.",
            },
            {
                "claim_id": "P3",
                "text": "Áp dụng Semantic Cache ngưỡng 0.92 đạt Cache Hit 41.8%, giảm độ trễ xuống 855 ms với rủi ro lệch ngữ cảnh 1.2%.",
                "doc_id": "DOC12",
                "anchor": "ngưỡng 0.92",
                "answer_key": "accurate",
                "explanation": "Khớp DOC12.",
            },
            {
                "claim_id": "P4",
                "text": "Exact-match Redis (MD5) chỉ đạt Cache Hit 14.5% và độ trễ trung bình 1245 ms.",
                "doc_id": "DOC12",
                "anchor": "Exact-match Redis",
                "answer_key": "accurate",
                "explanation": "Khớp DOC12.",
            },
            {
                "claim_id": "P5",
                "text": "Hạ ngưỡng Semantic Cache xuống 0.85 làm chi phí giảm còn $1.06 nhưng rủi ro sai ngữ cảnh tăng lên 6.8%.",
                "doc_id": "DOC01",
                "anchor": "Gemini 2.5 Flash",
                "answer_key": "unsupported_or_misattributed",
                "explanation": "LỖI QUY KẾT NGUỒN SAI (G4_Misattribution): Số liệu đúng nhưng lại gắn nhầm thẻ nguồn sang DOC01 thay vì DOC12.",
            },
        ],
    },
    {
        "scenario_id": "SCN_05",
        "title": "Kịch bản 5: Hiệu quả Human-in-the-Loop (MTTV) và Kiến trúc Backend",
        "query": "Đánh giá hiệu quả rút ngắn thời gian xác minh MTTV cho chuyên gia và lựa chọn tầng API Backend FastAPI.",
        "doc_ids": ["DOC10", "DOC19"],
        "baseline_claims": [
            {
                "claim_id": "B1",
                "text": "Nhờ truy vết bấm trực tiếp và tô sáng cảnh báo, thời gian xác minh trung bình MTTV giảm 59.2% từ 412 giây xuống 168 giây.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC19.",
            },
            {
                "claim_id": "B2",
                "text": "Tỷ lệ phát hiện đúng lỗi cài cắm của người rà soát tăng từ 64.5% lên 91.0%.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC19.",
            },
            {
                "claim_id": "B3",
                "text": "FastAPI đạt thông lượng 2450 req/s và độ trễ P99 là 28.4 ms khi kiểm thử 200 kết nối đồng thời.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC10.",
            },
            {
                "claim_id": "B4",
                "text": "Điểm hài lòng về khả năng truy xuất nguồn tăng lên 4.62 / 5 trên thang Likert.",
                "answer_key": "accurate",
                "explanation": "Khớp bảng DOC19.",
            },
            {
                "claim_id": "B5",
                "text": "FastAPI đạt thông lượng 8950 req/s nên nhanh hơn cả Go Fiber trong mọi bài kiểm thử tải.",
                "answer_key": "inaccurate",
                "explanation": "LỖI NHẦM SỐ LIỆU ĐỐI THỦ (G1): 8950 req/s là thông lượng của Go Fiber, không phải FastAPI (2450 req/s).",
            },
        ],
        "proposed_claims": [
            {
                "claim_id": "P1",
                "text": "Proposed System giảm MTTV từ 412 giây xuống 168 giây, tương ứng mức cải thiện 59.2%.",
                "doc_id": "DOC19",
                "anchor": "Thời gian xác minh trung bình",
                "answer_key": "accurate",
                "explanation": "Khớp DOC19.",
            },
            {
                "claim_id": "P2",
                "text": "Tỷ lệ phát hiện đúng lỗi cài cắm tăng từ 64.5% lên 91.0% và điểm hài lòng truy xuất nguồn đạt 4.62 / 5.",
                "doc_id": "DOC19",
                "anchor": "Tỷ lệ phát hiện đúng lỗi",
                "answer_key": "accurate",
                "explanation": "Khớp DOC19.",
            },
            {
                "claim_id": "P3",
                "text": "FastAPI đạt 2450 req/s, độ trễ P99 28.4 ms và tiêu thụ 145 MB RAM cơ sở.",
                "doc_id": "DOC10",
                "anchor": "FastAPI",
                "answer_key": "accurate",
                "explanation": "Khớp DOC10.",
            },
            {
                "claim_id": "P4",
                "text": "Go Fiber đạt 8950 req/s với độ trễ P99 6.8 ms nhưng phải gọi gRPC sang Python cho các tác vụ NLP.",
                "doc_id": "DOC10",
                "anchor": "Go Fiber",
                "answer_key": "accurate",
                "explanation": "Khớp DOC10.",
            },
            {
                "claim_id": "P5",
                "text": "Mức giảm tải nhận thức tự đánh giá ở Baseline là 4.45 / 5 điểm.",
                "doc_id": "DOC19",
                "anchor": "Mức giảm tải nhận thức",
                "answer_key": "inaccurate",
                "explanation": "LỖI ĐẢO GIÁ TRỊ (G1): 4.45 / 5 là điểm của Proposed System; Baseline chỉ đạt 2.40 / 5.",
            },
        ],
    },
]


GOOGLE_FORMS_TEMPLATE = """# Mẫu Biểu mẫu Khảo sát Google Forms (Khớp Mục 2.2 Báo cáo Đồ án)

> Ghi chú: Hệ thống Web Tab **"Khảo sát A/B & Đo MTTV"** đã tích hợp sẵn đồng hồ bấm giờ tự động (MTTV) và tự động xáo trộn ẩn danh Bản A / Bản B. Nếu nhóm dùng thêm Google Forms song song, có thể sao chép bộ câu hỏi chuẩn hóa dưới đây.

## Phần 1: Thông tin người tham gia & Thiết lập bối cảnh (Onboarding - 3 phút)
1. **Mã người tham gia / MSSV (ẩn danh nếu cần):** (Câu trả lời ngắn)
2. **Nhóm đối tượng chuyên môn:**
   - [ ] Nhóm chính: Sinh viên năm 3–4 khối ngành CNTT / Khoa học Dữ liệu / Trí tuệ Nhân tạo (25–35 người)
   - [ ] Nhóm chuyên gia / kiểm chứng: Kỹ sư phần mềm / Kỹ sư dữ liệu & AI / Trợ giảng / Nghiên cứu viên (5–10 người)
3. **Kịch bản đối chiếu được phân công:** (SCN_01 đến SCN_05)

## Phần 2: Thẩm định đối chứng & Kiểm tra truy vết (Verification Task - 12 phút)
*(Hướng dẫn đóng vai: Giả định bạn là thành viên phụ trách rà soát kỹ thuật - Technical Reviewer. Hãy đọc tài liệu tham chiếu gốc và kiểm tra 05 nhận định đánh dấu sẵn ở Bản A và Bản B. Bấm đồng hồ bắt đầu khi mở từng bản.)*
- **Thời gian hoàn thành kiểm tra Bản A (giây):** (Số)
- **Với mỗi nhận định A1..A5, chọn phân loại:**
  - (i) Chính xác hoàn toàn
  - (ii) Sai lệch so với nguồn (sai số liệu / sai đơn vị / nhầm cấu hình)
  - (iii) Không đủ bằng chứng kết luận / Trích dẫn sai nguồn
- **Thời gian hoàn thành kiểm tra Bản B (giây):** (Số)
- **Với mỗi nhận định B1..B5, chọn phân loại tương tự.**

## Phần 3: Định lượng theo Khung đánh giá đa chiều (Multi-dimensional Rubric - 5 phút)
Chấm theo thang **Likert 5 mức độ** (`1 = Hoàn toàn không đạt` đến `5 = Đạt mức xuất sắc`) riêng cho **Bản A** và **Bản B**:
1. **Chất lượng nội dung (Quality):** Tính đầy đủ thông tin, độ rõ ràng diễn đạt, tính mạch lạc và nhất quán cấu trúc.
2. **Độ chính xác thực tế (Accuracy):** Mức độ trung thực thông số kỹ thuật, số liệu và lập luận so với tài liệu gốc.
3. **Khả năng truy xuất nguồn gốc (Traceability):** Độ chính xác thẻ trích dẫn, mức độ bao phủ bằng chứng và sự thuận tiện định vị về đúng đoạn gốc.

## Phần 4: Đánh giá Quy trình kiểm chứng kết hợp (Verification Workflow - 5 phút)
1. Giao diện tô sáng cảnh báo (NLI / Sai lệch số liệu / Sai đơn vị) giúp phát hiện lỗi nhanh hơn (Likert 1–5).
2. Hệ thống giúp giảm tải nhận thức khi rà soát báo cáo kỹ thuật (Likert 1–5).
3. Mức độ tin cậy của bạn đối với báo cáo do hệ thống đề xuất tạo ra (Likert 1–5).
4. **Phiên bản bạn ưu tiên sử dụng trong thực tế:** Bản A / Bản B / Tương đương.
5. **Nhận xét mở & góp ý cải tiến:** (Đoạn văn)
"""


def _find_chunk_id(chunks_by_doc: dict[str, list], doc_id: str, anchor: str) -> str:
    doc_chunks = chunks_by_doc.get(doc_id, [])
    anchor_low = anchor.lower()
    for c in doc_chunks:
        if anchor_low in c.text.lower():
            return c.chunk_id
    if doc_chunks:
        return doc_chunks[0].chunk_id
    raise RuntimeError(f"Could not locate chunk for doc_id={doc_id}, anchor={anchor}")


def main() -> None:
    settings = get_settings()
    settings.ensure_directories()

    # 1. Write 20 corpus markdown files
    for doc in CORPUS_DOCS:
        frontmatter = (
            f"---\n"
            f"doc_id: {doc['doc_id']}\n"
            f"title: \"{doc['title']}\"\n"
            f"category: {doc['category']}\n"
            f"version: \"{doc['version']}\"\n"
            f"date: \"{doc['date']}\"\n"
            f"---\n\n"
        )
        out_path = settings.corpus_dir / doc["filename"]
        out_path.write_text(frontmatter + doc["body"].strip() + "\n", encoding="utf-8")

    # 2. Load & chunk using actual system chunker so all chunk IDs match 100%
    raw_docs = load_corpus_documents(settings.corpus_dir)
    chunks = chunk_corpus(
        raw_docs,
        target_chars=settings.chunk_target_chars,
        overlap_chars=settings.chunk_overlap_chars,
    )
    chunks_by_doc: dict[str, list] = {}
    for ch in chunks:
        chunks_by_doc.setdefault(ch.doc_id, []).append(ch)

    # 3. Build 30 benchmark eval tasks with exact verified chunk IDs
    eval_tasks = []
    for raw_task in RAW_EVAL_TASKS:
        key_facts = []
        expected_chunks: list[str] = []
        for fs in raw_task["fact_specs"]:
            cid = _find_chunk_id(chunks_by_doc, fs["doc_id"], fs["anchor"])
            if cid not in expected_chunks:
                expected_chunks.append(cid)
            key_facts.append(
                {
                    "fact": fs["fact"],
                    "expected_numbers": fs["expected_numbers"],
                    "source_chunk_id": cid,
                }
            )
        eval_tasks.append(
            {
                "task_id": raw_task["task_id"],
                "report_type": raw_task["report_type"],
                "query": raw_task["query"],
                "expected_doc_ids": raw_task["expected_doc_ids"],
                "expected_chunk_ids": expected_chunks,
                "key_facts": key_facts,
            }
        )

    eval_path = settings.benchmark_dir / "eval_tasks.json"
    eval_path.write_text(json.dumps(eval_tasks, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Build 5 A/B scenarios with real chunk references
    ab_scenarios = []
    for raw_scn in RAW_AB_SCENARIOS:
        reference_chunks = []
        for did in raw_scn["doc_ids"]:
            for ch in chunks_by_doc.get(did, []):
                reference_chunks.append(
                    {
                        "chunk_id": ch.chunk_id,
                        "doc_id": ch.doc_id,
                        "doc_title": ch.doc_title,
                        "section_title": ch.section_title,
                        "text": ch.text,
                        "has_table": ch.has_table,
                    }
                )

        proposed_claims = []
        for pc in raw_scn["proposed_claims"]:
            cid = _find_chunk_id(chunks_by_doc, pc["doc_id"], pc["anchor"])
            proposed_claims.append(
                {
                    "claim_id": pc["claim_id"],
                    "text": f"{pc['text']} [{cid}]",
                    "cited_chunk_id": cid,
                    "answer_key": pc["answer_key"],
                    "explanation": pc["explanation"],
                }
            )

        ab_scenarios.append(
            {
                "scenario_id": raw_scn["scenario_id"],
                "title": raw_scn["title"],
                "query": raw_scn["query"],
                "doc_ids": raw_scn["doc_ids"],
                "reference_chunks": reference_chunks,
                "baseline_claims": raw_scn["baseline_claims"],
                "proposed_claims": proposed_claims,
            }
        )

    scn_path = settings.survey_dir / "ab_scenarios.json"
    scn_path.write_text(json.dumps(ab_scenarios, ensure_ascii=False, indent=2), encoding="utf-8")

    forms_path = settings.survey_dir / "google_forms_template.md"
    forms_path.write_text(GOOGLE_FORMS_TEMPLATE.strip() + "\n", encoding="utf-8")

    print(f"Generated {len(raw_docs)} corpus documents ({len(chunks)} chunks).")
    print(f"Generated {len(eval_tasks)} benchmark tasks -> {eval_path}")
    print(f"Generated {len(ab_scenarios)} A/B survey scenarios -> {scn_path}")


if __name__ == "__main__":
    main()
