---
doc_id: DOC18
title: "An toàn dữ liệu và phòng chống Prompt Injection gián tiếp trong kho tài liệu RAG"
category: Security
version: "1.2"
date: "2026-09"
---

# An toàn dữ liệu và phòng chống Prompt Injection gián tiếp trong kho tài liệu RAG

## 1. Nguy cơ tấn công từ tài liệu đầu vào
Trong kho tài liệu kỹ thuật dùng chung, kẻ tấn công hoặc lỗi biên tập có thể chèn chỉ dẫn độc hại vào tài liệu tham chiếu (Indirect Prompt Injection) hoặc giả mạo bảng số liệu. Nếu bước kiểm định đầu vào (`Input Validation`) bị bỏ qua, LLM có thể làm theo chỉ dẫn ẩn thay vì tổng hợp đúng sự thật.

## 2. Hiệu quả các biện pháp phòng vệ lớp đầu vào và đầu ra
| Biện pháp bảo vệ | Tỷ lệ chặn Prompt Injection | Tỷ lệ cảnh báo sai (False Positive) | Độ trễ bổ sung |
| :--- | :--- | :--- | :--- |
| Không kiểm định đầu vào | 0.0% | 0.0% | 0 ms |
| Bộ lọc từ khóa & phân tách thẻ XML nguồn | 78.5% | 2.4% | 3 ms |
| Kết hợp XML Sandboxing + Kiểm chứng NLI đầu ra | 94.0% | 3.1% | 125 ms |

## 3. Khuyến nghị bảo mật
Bao bọc từng đoạn bằng chứng trong cặp thẻ cấu trúc rõ ràng và kết hợp kiểm chứng NLI đầu ra giúp chặn được 94.0% các cuộc tấn công sai lệch nội dung trong khi tỷ lệ cảnh báo nhầm được giữ ở mức thấp 3.1%.
