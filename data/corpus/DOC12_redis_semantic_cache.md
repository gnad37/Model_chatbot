---
doc_id: DOC12
title: "Tối ưu chi phí và độ trễ bằng Semantic Cache với Redis Stack"
category: Performance Optimization
version: "1.1"
date: "2026-09"
---

# Tối ưu chi phí và độ trễ bằng Semantic Cache với Redis Stack

## 1. Nguyên lý bộ nhớ đệm ngữ nghĩa
Nhiều kỹ sư thường đặt các câu hỏi tương đồng về mặt ý nghĩa như "So sánh độ trễ Q4_K_M và INT8" và "Độ trễ khác nhau thế nào giữa INT8 với Q4_K_M". Thay vì gọi lại LLM từ đầu mất hàng giây và tốn phí API, Semantic Cache đối chiếu vector câu hỏi với ngưỡng tương đồng cosine `>= 0.92`.

## 2. Hiệu quả đo được trên 1000 truy vấn lặp lại có biến thể
| Cấu hình Cache | Tỷ lệ Cache Hit | Độ trễ trung bình toàn hệ thống | Chi phí LLM trên 1000 truy vấn | Rủi ro trả lời sai ngữ cảnh |
| :--- | :--- | :--- | :--- | :--- |
| Không sử dụng Cache | 0.0% | 1450 ms | $2.40 | 0.0% |
| Exact-match Redis (MD5) | 14.5% | 1245 ms | $2.05 | 0.0% |
| Semantic Cache (ngưỡng 0.92) | 41.8% | 855 ms | $1.40 | 1.2% |
| Semantic Cache (ngưỡng 0.85) | 56.0% | 650 ms | $1.06 | 6.8% |

## 3. Ngưỡng an toàn cho báo cáo kỹ thuật
Ngưỡng cosine `0.92` giúp đạt tỷ lệ Cache Hit 41.8%, giảm chi phí API từ $2.40 xuống $1.40 (tiết kiệm 41.7%) và giảm độ trễ trung bình từ 1450 ms xuống 855 ms mà rủi ro lệch ngữ cảnh chỉ là 1.2%. Ngược lại, hạ ngưỡng xuống `0.85` làm rủi ro trả nhầm báo cáo tăng vọt lên 6.8%.
