---
doc_id: DOC01
title: "Đánh giá hiệu năng các mô hình ngôn ngữ lớn cho báo cáo kỹ thuật tiếng Việt"
category: LLM Benchmark
version: "2.1"
date: "2026-09"
---

# Đánh giá hiệu năng các mô hình ngôn ngữ lớn cho báo cáo kỹ thuật tiếng Việt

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
