---
doc_id: DOC08
title: "Hệ thống phân loại lỗi (Error Taxonomy) trong báo cáo kỹ thuật LLM-RAG"
category: Evaluation Standard
version: "1.6"
date: "2026-09"
---

# Hệ thống phân loại lỗi (Error Taxonomy) trong báo cáo kỹ thuật LLM-RAG

## 1. Ba nhóm nguyên nhân gốc rễ
Để bóc tách rành mạch trách nhiệm giữa tầng truy xuất, tầng sinh văn bản và chất lượng dữ liệu đầu vào, hệ thống phân loại mọi sai sót thành chín mã lỗi thuộc ba nhóm: Lỗi tầng truy xuất (`R1`, `R2`), Lỗi tầng suy diễn tạo sinh (`G1` đến `G5`) và Nhiễu dữ liệu đầu vào (`I1`, `I2`).

## 2. Phân bố tỷ lệ lỗi trước và sau khi áp dụng kiểm chứng
| Mã lỗi | Mô tả lỗi | Tỷ lệ ở Baseline RAG | Tỷ lệ ở Proposed System | Tỷ lệ được chặn/cảnh báo tự động |
| :--- | :--- | :--- | :--- | :--- |
| R1_Missing_Evidence_Chunk | Không truy xuất được đoạn bằng chứng gốc | 18.4% | 6.2% | 82.0% |
| G1_Intrinsic_Numeric_Error | Sai lệch con số hoặc thông số kỹ thuật | 14.8% | 2.1% | 96.4% |
| G2_Unit_Mismatch | Nhầm lẫn đơn vị đo (ms sang s, MB sang GB) | 7.2% | 0.8% | 98.0% |
| G3_Extrinsic_Hallucination | Suy diễn kết luận không có trong nguồn | 21.5% | 4.3% | 86.7% |
| G4_Misattribution | Gắn thẻ trích dẫn sang sai đoạn tài liệu | 16.0% | 3.5% | 89.2% |
| G5_Broken_Or_Missing_Citation | Thiếu trích dẫn hoặc mã nguồn không tồn tại | 89.0% | 1.4% | 100.0% |

## 3. Ý nghĩa đối với rà soát viên kỹ thuật
Nhờ chuẩn hóa Error Taxonomy, tỷ lệ thiếu hoặc gãy trích dẫn (`G5`) giảm từ 89.0% ở Baseline xuống 1.4% ở hệ thống đề xuất, đồng thời 96.4% lỗi sai số liệu (`G1`) và 98.0% lỗi nhầm đơn vị (`G2`) được hệ thống tô sáng cảnh báo trước khi gửi đến chuyên gia nghiệm thu.
