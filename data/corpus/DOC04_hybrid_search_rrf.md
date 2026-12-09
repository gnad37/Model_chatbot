---
doc_id: DOC04
title: "Hiệu quả của Hybrid Search (BM25 + Dense Vector) và Reciprocal Rank Fusion"
category: Information Retrieval
version: "1.5"
date: "2026-09"
---

# Hiệu quả của Hybrid Search (BM25 + Dense Vector) và Reciprocal Rank Fusion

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
