---
doc_id: DOC17
title: "Giám sát vận hành và thu thập nhật ký tự động cho hệ thống LLM-RAG"
category: Monitoring & Ops
version: "1.0"
date: "2026-09"
---

# Giám sát vận hành và thu thập nhật ký tự động cho hệ thống LLM-RAG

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
