# FinSight miễn phí, cập nhật mỗi ngày

Mô hình này không chạy worker liên tục:

```text
Render Free web → PostgreSQL Free (Supabase/Neon)
GitHub Actions mỗi ngày → RSS → PostgreSQL
```

Web chỉ đọc dữ liệu đã lưu. Workflow chạy lúc 16:30 giờ Việt Nam từ thứ Hai
đến thứ Sáu, có hai job:

- `news`: chạy migration rồi lấy tin RSS. Không cần nguồn giá.
- `prices`: tắt mặc định từ 25/12/2026. Lý do: 32 lần chạy theo lịch liên tiếp từ
  10/11 đến 24/12/2026 đều lỗi ở bước đăng nhập Vnstock. Nhà cung cấp ngừng xác thực
  bản cũ từ 10/11/2026, và PyPI cách ly dự án này từ 24/09/2026. Muốn bật lại phải có
  nguồn giá khác, viết provider cho nó, rồi đặt biến `PRICE_SYNC_ENABLED` là `true`.

Trước ngày đó mọi bước chạy nối nhau, nên giá lỗi thì tin cũng dừng. Giờ mỗi bước tự
báo kết quả, và lưu một dòng vào bảng `provider_job_runs`.
Một lần chạy thủ công được thực hiện ở GitHub Actions > Daily market data sync
> Run workflow.

## Chuẩn bị PostgreSQL

1. Tạo project miễn phí trên Supabase hoặc Neon.
2. Lấy chuỗi kết nối PostgreSQL trực tiếp, không dùng chuỗi qua pooler nếu
   provider báo lỗi với asyncpg.
3. Giữ chuỗi này trong GitHub Secret `MARKET_DATABASE_URL`.

## Tạo GitHub Secrets

Trong Settings > Secrets and variables > Actions, thêm:

- `MARKET_DATABASE_URL`: chuỗi PostgreSQL của Supabase/Neon.
- `MARKET_JWT_SECRET`: chuỗi ngẫu nhiên tối thiểu 32 byte.

`VNSTOCK_API_KEY` không còn được dùng, có thể xoá.

## Deploy web

Trong Render chọn New > Blueprint, chọn branch `main`; Render sẽ tự đọc file
`render.yaml`. Khi được hỏi `DATABASE_URL`, nhập cùng database URL nhưng
chỉ ở biến môi trường Render. Đặt `CORS_ORIGINS` bằng đúng URL `onrender.com`.

Blueprint này không tạo worker, Redis hay persistent disk trả phí. Web Free có
thể ngủ khi không có truy cập; lần mở đầu có thể chậm.

## Giới hạn cần nói rõ

- Giá là giá thật của lần đồng bộ cuối, không phải realtime. Từ 10/11/2026 không có
  giá mới.
- RSS chỉ giữ tin gần đây. Tin trong thời gian workflow hỏng không lấy lại được.
- Workflow có thể chạy trễ hoặc thất bại; UI phải giữ `asOf` và `stale`.
- Lịch sử giá mới có một phần trong 1.516 mã, vì mỗi lần chỉ xử lý một lô 50 mã.
- GitHub Actions và gói database miễn phí có hạn mức, có thể cần chạy thủ công
  hoặc chuyển sang gói trả phí khi dự án tăng.
