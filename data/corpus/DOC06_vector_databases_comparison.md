---
doc_id: DOC06
title: "Đánh giá hiệu năng các cơ sở dữ liệu Vector (FAISS, ChromaDB, Qdrant, pgvector)"
category: Infrastructure
version: "1.1"
date: "2026-09"
---

# Đánh giá hiệu năng các cơ sở dữ liệu Vector (FAISS, ChromaDB, Qdrant, pgvector)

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
