---
doc_id: DOC09
title: "Benchmark các Inference Engine phục vụ LLM: vLLM, TensorRT-LLM và llama.cpp"
category: Inference Optimization
version: "1.2"
date: "2026-09"
---

# Benchmark các Inference Engine phục vụ LLM: vLLM, TensorRT-LLM và llama.cpp

## 1. Kịch bản tải đồng thời trên máy chủ
Khi nhiều thành viên hoặc dịch vụ cùng gửi yêu cầu sinh báo cáo kỹ thuật, cơ chế Continuous Batching và PagedAttention đóng vai trò quyết định thông lượng. Thử nghiệm đo khả năng phục vụ mô hình 7B với tải 16 người dùng đồng thời trên máy chủ GPU 24 GB VRAM (RTX 4090) và so sánh với chạy đơn lẻ trên RTX 3050 6 GB.

## 2. Bảng hiệu năng các Inference Engine
| Engine | Phần cứng thử nghiệm | Tải đồng thời | Thông lượng tổng | Độ trễ P95 hoàn tất báo cáo | RAM/VRAM đỉnh |
| :--- | :--- | :--- | :--- | :--- | :--- |
| TensorRT-LLM (FP8/INT8) | RTX 4090 24GB | 16 requests | 1240 tok/s | 1.45 s | 16.2 GB |
| vLLM (AWQ 4-bit) | RTX 4090 24GB | 16 requests | 980 tok/s | 1.82 s | 14.8 GB |
| Ollama / llama.cpp (Q4_K_M) | RTX 4090 24GB | 4 requests | 215 tok/s | 3.10 s | 6.4 GB |
| Ollama / llama.cpp (Q4_K_M) | RTX 3050 6GB | 1 request | 38.4 tok/s | 6.85 s | 4.8 GB |

## 3. Kết luận chọn công cụ
Với môi trường cá nhân hoặc phòng thí nghiệm dùng GPU 6 GB VRAM, `Ollama` dựa trên `llama.cpp` là lựa chọn khả thi nhất vì chỉ chiếm 4.8 GB VRAM. Đối với triển khai tập trung cho toàn doanh nghiệp cần phục vụ 16 yêu cầu đồng thời, `vLLM` đạt 980 tok/s và độ trễ P95 là 1.82 s, nhanh gấp 4.5 lần so với Ollama trên cùng phần cứng.
