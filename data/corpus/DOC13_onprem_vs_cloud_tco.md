---
doc_id: DOC13
title: "Phân tích chi phí sở hữu (TCO) giữa triển khai LLM On-Premise và Cloud API"
category: Cost & TCO
version: "1.2"
date: "2026-09"
---

# Phân tích chi phí sở hữu (TCO) giữa triển khai LLM On-Premise và Cloud API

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
