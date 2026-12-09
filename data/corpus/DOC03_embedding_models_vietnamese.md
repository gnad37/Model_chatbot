---
doc_id: DOC03
title: "So sánh mô hình Embedding đa ngữ cho truy xuất tài liệu kỹ thuật"
category: Information Retrieval
version: "1.2"
date: "2026-09"
---

# So sánh mô hình Embedding đa ngữ cho truy xuất tài liệu kỹ thuật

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
