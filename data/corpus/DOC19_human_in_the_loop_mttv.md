---
doc_id: DOC19
title: "Nghiên cứu hiệu quả Human-in-the-Loop và chỉ số Thời gian xác minh trung bình (MTTV)"
category: Human-Computer Interaction
version: "1.5"
date: "2026-09"
---

# Nghiên cứu hiệu quả Human-in-the-Loop và chỉ số Thời gian xác minh trung bình (MTTV)

## 1. Khó khăn khi thẩm định báo cáo không có truy vết
Theo quan sát thực nghiệm bằng phương pháp ghi hình màn hình và suy nghĩ thành lời (think-aloud protocol), khi kiểm tra một báo cáo sinh bởi RAG thông thường, kỹ sư phải dùng tổ hợp `Ctrl+F` và đọc lướt toàn bộ nhiều tài liệu gốc để tìm từng con số. Quá trình chuyển ngữ cảnh liên tục làm tăng tải nhận thức và dễ bỏ sót lỗi tinh vi.

## 2. Kết quả đo nghiệm thu trên hai nhóm rà soát viên
| Chỉ số đánh giá người dùng | Baseline RAG (đọc đối chiếu thủ công) | Proposed System (trích dẫn bấm trực tiếp + tô sáng cảnh báo) | Mức cải thiện |
| :--- | :--- | :--- | :--- |
| Thời gian xác minh trung bình (MTTV) | 412 giây (6.9 phút) | 168 giây (2.8 phút) | Giảm 59.2% |
| Tỷ lệ phát hiện đúng lỗi cài cắm | 64.5% | 91.0% | Tăng 26.5 điểm % |
| Điểm hài lòng Truy xuất nguồn (Likert 5) | 2.15 / 5 | 4.62 / 5 | Tăng 114.9% |
| Mức giảm tải nhận thức tự đánh giá | 2.40 / 5 | 4.45 / 5 | Tăng 85.4% |

## 3. Kết luận thực tiễn
Việc cung cấp liên kết nhấp trực tiếp `[DOCxx_Cyy]` mở đúng đoạn bằng chứng gốc kết hợp tô sáng cảnh báo các câu có NLI hoặc số liệu bất thường giúp rút ngắn MTTV xuống 168 giây (giảm 59.2% thời gian kiểm tra) và nâng tỷ lệ phát hiện đúng lỗi tinh vi từ 64.5% lên 91.0%.
