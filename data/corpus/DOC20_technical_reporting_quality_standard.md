---
doc_id: DOC20
title: "Chuẩn mực chất lượng, độ chính xác và khả năng truy vết trong báo cáo kỹ thuật"
category: Evaluation Standard
version: "2.0"
date: "2026-09"
---

# Chuẩn mực chất lượng, độ chính xác và khả năng truy vết trong báo cáo kỹ thuật

## 1. Khung đánh giá ba trụ cột cốt lõi
Một báo cáo kỹ thuật do AI hỗ trợ được xem là đạt chuẩn nghiệm thu khi đáp ứng đồng bộ ba trụ cột: Chất lượng nội dung (`Quality`), Độ chính xác thực tế (`Accuracy / Faithfulness`) và Khả năng truy xuất nguồn gốc cấp độ hạt mịn (`Fine-grained Traceability`).

## 2. Ngưỡng đạt chuẩn của khung đánh giá tự động
| Trụ cột đánh giá | Chỉ số thành phần | Ngưỡng tối thiểu đạt chuẩn | Ngưỡng mục tiêu xuất sắc | Trọng số tổng hợp |
| :--- | :--- | :--- | :--- | :--- |
| Chất lượng nội dung (Quality) | Structure, Completeness, Clarity | 0.70 | >= 0.85 | 30% |
| Độ chính xác thực tế (Accuracy) | Faithfulness, Numeric Accuracy, Context Recall | 0.80 | >= 0.90 | 40% |
| Khả năng truy vết (Traceability) | Citation Coverage, Precision, Recall | 0.85 | >= 0.92 | 30% |

## 3. Quy tắc nghiệm thu bốn phần của báo cáo chuẩn
Báo cáo kỹ thuật đầu ra phải được tổ chức theo bốn phân đoạn chuẩn hóa gồm: (1) Mục tiêu và Phạm vi, (2) Thông số và Kết quả Thực nghiệm, (3) Phân tích Kỹ thuật và Đối chiếu, (4) Kết luận và Khuyến nghị. Độ chính xác thực tế chiếm trọng số cao nhất 40% vì bất kỳ sai lệch số liệu hay đơn vị đo nào đều có thể dẫn đến quyết định kiến trúc sai lầm.
