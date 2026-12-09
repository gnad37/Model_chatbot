---
doc_id: DOC14
title: "Đánh giá công cụ trích xuất bảng số liệu từ tài liệu PDF kỹ thuật"
category: Data Ingestion
version: "1.1"
date: "2026-09"
---

# Đánh giá công cụ trích xuất bảng số liệu từ tài liệu PDF kỹ thuật

## 1. Nguy cơ nhiễu từ dữ liệu đầu vào (Input Noise I2)
Tài liệu kỹ thuật thực tế thường lưu ở định dạng PDF có bảng nhiều cột hoặc ô gộp. Nếu công cụ trích xuất đọc sai thứ tự cột, dữ liệu đầu vào vector DB sẽ bị xáo trộn ngay từ gốc (`I2_Table_Parse_Degradation`), khiến tầng sinh văn bản dù trung thực cũng trích nhầm số liệu.

## 2. Kết quả thử nghiệm trên 80 bảng kỹ thuật PDF phức tạp
| Công cụ trích xuất | Độ chính xác cấu trúc bảng (TEDS) | Tỷ lệ sai lệch số sau parse | Tốc độ xử lý / trang | Yêu cầu GPU |
| :--- | :--- | :--- | :--- | :--- |
| pypdf (Text-only) | 61.4% | 19.5% | 12 ms | Không |
| pdfplumber (Rule-based) | 82.8% | 6.4% | 85 ms | Không |
| PyMuPDF (fitz blocks) | 80.5% | 7.8% | 24 ms | Không |
| Docling / Layout OCR | 94.6% | 1.2% | 680 ms | Khuyến nghị |

## 3. Biện pháp phòng ngừa trong pipeline
Sử dụng `pypdf` chỉ đạt 61.4% điểm TEDS và gây sai lệch tới 19.5% số liệu bảng phức tạp. Để đạt độ tin cậy cao mà vẫn chạy được không cần GPU, nên ưu tiên chuyển tài liệu chuẩn sang Markdown có cấu trúc hoặc kết hợp `pdfplumber` (82.8% TEDS) cùng bước kiểm định chất lượng đầu vào tự động.
