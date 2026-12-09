---
doc_id: DOC02
title: "Ảnh hưởng của lượng tử hóa FP16, INT8 và Q4_K_M trên GPU VRAM 6GB"
category: Inference Optimization
version: "1.4"
date: "2026-09"
---

# Ảnh hưởng của lượng tử hóa FP16, INT8 và Q4_K_M trên GPU VRAM 6GB

## 1. Bối cảnh phần cứng phổ thông
Phần lớn máy tính cá nhân của kỹ sư và sinh viên sử dụng GPU có dung lượng bộ nhớ 6 GB đến 8 GB VRAM. Với mô hình 7B tham số, định dạng gốc FP16 đòi hỏi khoảng 14.4 GB VRAM nên không thể nạp hoàn toàn lên GPU 6 GB và buộc phải chia tải sang CPU RAM, gây nghẽn băng thông PCIe.

## 2. Kết quả đo bộ nhớ và suy giảm chất lượng
| Cấu hình lượng tử hóa | VRAM sử dụng | Độ trễ token đầu (TTFT) | Tốc độ sinh | Perplexity tiếng Việt | Suy giảm độ chính xác |
| :--- | :--- | :--- | :--- | :--- | :--- |
| FP16 (Offload 55% CPU) | 5.9 GB | 1840 ms | 4.6 tok/s | 6.12 | 0.0% |
| INT8 (Q8_0) | 7.6 GB | 920 ms | 14.2 tok/s | 6.18 | 0.4% |
| Q4_K_M (Full GPU) | 4.8 GB | 215 ms | 38.4 tok/s | 6.41 | 1.9% |
| Q4_0 (Full GPU) | 4.2 GB | 190 ms | 43.1 tok/s | 6.79 | 3.7% |

## 3. Khuyến nghị cấu hình triển khai
Định dạng `Q4_K_M` là điểm cân bằng tối ưu cho GPU 6 GB VRAM vì giữ được dung lượng dưới ngưỡng 5.0 GB (còn dư 1.2 GB cho KV Cache ngữ cảnh 4096 tokens) và tốc độ 38.4 tok/s nhanh gấp 8.3 lần so với FP16 offload CPU, trong khi mức suy giảm độ chính xác chỉ là 1.9%.
