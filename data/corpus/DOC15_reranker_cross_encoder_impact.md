---
doc_id: DOC15
title: "Tác động của Cross-Encoder Reranker tới độ chính xác truy xuất RAG"
category: Information Retrieval
version: "1.0"
date: "2026-09"
---

# Tác động của Cross-Encoder Reranker tới độ chính xác truy xuất RAG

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
