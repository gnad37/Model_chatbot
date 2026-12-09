---
doc_id: DOC05
title: "So sánh chiến lược phân đoạn văn bản và bảo toàn bảng số liệu kỹ thuật"
category: Data Ingestion
version: "1.3"
date: "2026-09"
---

# So sánh chiến lược phân đoạn văn bản và bảo toàn bảng số liệu kỹ thuật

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
