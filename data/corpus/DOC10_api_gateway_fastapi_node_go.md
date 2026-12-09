---
doc_id: DOC10
title: "Đánh giá kiến trúc API Backend cho hệ thống RAG: FastAPI, Node.js và Go Fiber"
category: Backend Architecture
version: "1.0"
date: "2026-09"
---

# Đánh giá kiến trúc API Backend cho hệ thống RAG: FastAPI, Node.js và Go Fiber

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
