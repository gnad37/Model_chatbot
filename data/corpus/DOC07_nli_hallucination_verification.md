---
doc_id: DOC07
title: "Kiểm chứng tính trung thực báo cáo bằng mô hình NLI và đối chiếu đa tầng"
category: Verification
version: "2.0"
date: "2026-09"
---

# Kiểm chứng tính trung thực báo cáo bằng mô hình NLI và đối chiếu đa tầng

## 1. Cơ chế suy diễn ngôn ngữ tự nhiên (Natural Language Inference)
Mô hình NLI phân loại mối quan hệ giữa đoạn bằng chứng gốc (`Premise`) và nhận định trong báo cáo (`Hypothesis`) thành ba nhãn: `Entailment` (được hỗ trợ), `Neutral` (không đủ căn cứ) và `Contradiction` (mâu thuẫn). Tuy nhiên, NLI đơn thuần thường nhạy cảm kém với sai lệch số thập phân nhỏ như `91.2%` bị biến thành `94.2%`.

## 2. Kết quả phát hiện lỗi của từng tầng kiểm chứng
| Tầng kiểm chứng | F1 phát hiện sai số liệu | F1 phát hiện suy diễn quá đà | F1 phát hiện gán sai nguồn | Độ trễ / 10 nhận định |
| :--- | :--- | :--- | :--- | :--- |
| Chỉ dùng Cosine Similarity | 41.2% | 58.6% | 52.0% | 18 ms |
| Chỉ dùng mDeBERTa-v3 NLI | 56.4% | 83.2% | 74.5% | 420 ms |
| Regex Số liệu + Đơn vị | 95.8% | 22.0% | 68.4% | 4 ms |
| Quy trình kết hợp 4 tầng | 96.4% | 86.7% | 89.2% | 445 ms |

## 3. Kết luận thiết kế Verification Workflow
Kết hợp đồng thời bốn tầng kiểm tra gồm: tính hợp lệ mã `[DocID_ChunkID]`, chuẩn hóa số liệu-đơn vị, độ tương đồng ngữ nghĩa và phân loại NLI nâng chỉ số F1 phát hiện sai số liệu lên 96.4% và gán sai nguồn lên 89.2%, với tổng thời gian kiểm chứng chỉ khoảng 445 ms cho một báo cáo 10 nhận định.
