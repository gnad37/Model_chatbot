# Khắc phục bảo mật (Pentest Remediation)

Tài liệu này tóm tắt các thay đổi vá lỗi theo báo cáo kiểm thử xâm nhập, ánh xạ
1–1 với mã phát hiện (H-xx / M-xx / L-xx) và nêu rõ các mục còn cần hạ tầng ngoài.

## Cấu hình bảo mật mới (biến môi trường)

Xem `.env.example`. Khi chạy thật nên đặt:

```
ENV=prod
CORS_ALLOW_ORIGINS=https://model-chatbot.vercel.app
SURVEY_BLIND_SECRET=<chuỗi ngẫu nhiên dài, giữ bí mật>
```

`ENV=prod` tự động tắt `/docs`, `/openapi.json` và chức năng nạp tài liệu kho.

## Ánh xạ phát hiện → thay đổi

| ID | Trạng thái | Thay đổi chính |
|----|-----------|----------------|
| **H-01** Không auth/không rate limit | ✅ Vá | Middleware rate-limit theo IP (`src/api/security.py`, `src/api/app.py`): compare 10/phút, verify 20/phút, experiment 3/giờ, upload 5/giờ, survey 30/phút. Trả 429 + `Retry-After`. Frontend `fetchJson` retry backoff khi gặp 429. `/api/experiments/run` chặn `limit` tối đa 10. |
| **H-02** Đầu độc khảo sát | ✅ Vá (phần code) | Dedupe `(participant_id, scenario_id)` → 409. `mttv` max siết còn 1800s. Phiếu có thời gian soi < 5s bị gắn `low_quality` và loại khỏi `/api/survey/stats`. Lưu `ip_hash` (băm 1 chiều) + `user_agent` để hậu kiểm. |
| **H-03** Vô hiệu khảo sát mù | ✅ Vá | Server tự quyết thứ tự A/B và **không gửi mapping** cho client; chỉ phát `session_id` mờ. Mapping suy lại server-side bằng HMAC(secret, session). Bỏ `shown_as_a/b` khỏi response lẫn payload; server không còn tin client. Nhãn thật chỉ lộ trong response của submit. |
| **M-01** Prompt injection gián tiếp | ✅ Vá | System prompt phân vai dữ liệu/chỉ thị rõ ràng; nội dung nguồn bọc thẻ `<source>`, chặn phá thẻ, escape thuộc tính. Thêm `neutralize_injection()` defang các câu lệnh ghi đè phổ biến + ghi log cờ. UI ghi rõ "NLI: heuristic". |
| **M-02** Thiếu security headers | ✅ Vá | Middleware gắn CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy (giữ HSTS) cho **mọi** response (toàn bộ request đi qua function nên áp dụng cả trang tĩnh). |
| **M-03** `report_text` không giới hạn | ✅ Vá | `max_length=100_000`; `candidate_chunk_ids` tối đa 50. |
| **M-04** Upload không whitelist | ✅ Vá | Kiểm magic byte (`%PDF`, UTF-8 cho .md/.txt), giới hạn 5 MB, chống zip-bomb + từ chối khai báo thực thể XML trong `.docx`. |
| **M-05** Ghi corpus không kiểm soát | ✅ Vá (prod) | `/api/corpus/upload` bị tắt (403) khi `ENV=prod` hoặc `ALLOW_CORPUS_UPLOAD=false`, giữ kho benchmark cố định. |
| **M-06** Lộ đường dẫn tuyệt đối | ✅ Vá | `/api/corpus*` chỉ trả basename của `source_path`. |
| **M-07** `/docs`, `/openapi.json` công khai | ✅ Vá | Tắt khi `ENV=prod` (hoặc `EXPOSE_API_DOCS=false`). |
| **M-08** Thiếu `Cache-Control: no-store` | ✅ Vá | Middleware ép `no-store` cho mọi path `/api/*` (HTML giữ cache bình thường). |
| **L-01** `latency_ms` hiển thị như % | ✅ Vá | `renderSummaryTable` format ms cho metric thời lượng. |
| **L-02** Số liệu công bố lệch dữ liệu | ⚠️ Một phần | Dashboard nay nhận thêm `created_at` để biết số liệu từ lần chạy nào. **Cần chạy lại full 30 task** bằng `scripts/run_experiments.py` rồi chốt kết quả — không thực hiện được trong PR vì cần GEMINI_API_KEY. |
| **L-03** Backend không nhất quán / nhãn phóng đại | ⚠️ Một phần | UI ghi chú NLI heuristic. Việc thống nhất nhãn `embedding_backend` giữa `/api/health` và summary cần chạy lại benchmark cùng cấu hình. |
| **L-04** `esc()` không escape nháy đơn | ✅ Vá | Thêm `'` → `&#39;`. |
| **L-05** Attribute từ regex không whitelist | ✅ Vá | Lọc còn `[A-Za-z0-9_]` khi dựng `data-chunk`. |
| **L-06** Không có robots.txt | ✅ Vá | Route `/robots.txt` trả `Disallow: /`. |
| **L-07** CORS động | ✅ Vá | Dùng allow-list từ `CORS_ALLOW_ORIGINS` (mặc định `*` chỉ cho dev). |

## Còn lại cần hạ tầng / thao tác thủ công (ngoài phạm vi code)

1. **Rate limit toàn cục giữa nhiều instance serverless**: limiter hiện nằm trong
   bộ nhớ từng instance (đã chặn được kịch bản "1 người mở nhiều tab" vì rơi vào
   cùng instance nóng). Muốn chính xác tuyệt đối, nối `RateLimiter` sang Upstash
   Redis — chỗ cắm đã ghi chú trong `src/api/security.py`.
2. **Độ bền dữ liệu khảo sát (M-05)**: hiện ghi file trong `/tmp` (ephemeral trên
   Vercel). Trước khi thu dữ liệu thật nên chuyển sang Postgres/Supabase. Cấu trúc
   bản ghi + dedupe đã sẵn sàng để chuyển thẳng sang bảng có `UNIQUE(participant_id, scenario_id)`.
3. **CAPTCHA/Turnstile** cho 2 form công khai: cần khóa site/secret của Cloudflare.
4. **Chạy lại benchmark full 30 task** (L-02/L-03) để chốt số liệu đúng, cần `GEMINI_API_KEY`.
5. **Dọn dữ liệu test** (`participant_id = pentest_bot`, v.v.) khỏi kho khảo sát trước khi thu thật.
6. **Khảo sát mù chặt hơn**: đặt `SURVEY_REVEAL_VERIFICATION_HINTS=false` nếu không
   muốn hiển thị cảnh báo kiểm chứng của hệ thống đề xuất (lưu ý: đây là *biến can
   thiệp* của nghiên cứu — tắt đi sẽ không còn đo được tác dụng hỗ trợ của hệ thống).
