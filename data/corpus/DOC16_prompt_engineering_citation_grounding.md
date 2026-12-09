---
doc_id: DOC16
title: "Kỹ thuật Prompt Engineering ép buộc trích dẫn hạt mịn và giảm suy diễn"
category: Generation Control
version: "1.4"
date: "2026-09"
---

# Kỹ thuật Prompt Engineering ép buộc trích dẫn hạt mịn và giảm suy diễn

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
