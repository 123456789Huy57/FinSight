# FinSight

Web đọc tin chứng khoán Việt Nam cạnh phản ứng giá. Mỗi bản tin được gắn với mã cổ phiếu liên quan, rồi đo biến động giá sau 1 phiên và 5 phiên so với VN-Index.

Dự án cá nhân của Nguyễn Quang Huy, làm từ 06/2026 đến 11/2026. FinSight không đưa khuyến nghị mua bán.

![Trang tổng quan, chạy bằng dữ liệu minh hoạ](docs/images/tong-quan.jpg)

Ảnh trong README chụp từ bản chạy local với dữ liệu minh hoạ, không phải giá thị trường thật.

Bổ sung ngày 25/12/2026, có AI viết code: phần "Vì sao gắn mã" ở trang Tin tức, thông báo khi máy chủ miễn phí đang khởi động, đồng bộ tin tách khỏi giá, dải báo giá cũ. Chi tiết ở cuối [nhật ký](docs/backend-log.md).

## Trạng thái dữ liệu, ngày 25/12/2026

- **Giá đã dừng.** Lần đồng bộ thành công cuối trên GitHub Actions là ngày 10/11/2026. Từ đó tới 24/12, cả 32 lần chạy theo lịch đều lỗi ở bước đăng nhập Vnstock. Nhà cung cấp [ngừng xác thực bản cũ từ 10/11/2026](https://vnstocks.com/onboard-member/migration). Dự án này cũng [bị PyPI cách ly từ 24/09/2026](https://pypi.org/project/vnstock/), nên mình tắt job giá và không cài gói đó nữa.
- **Tin có job riêng.** Trước đây giá lỗi thì tin cũng dừng. Tin trong thời gian đó không lấy lại được, vì RSS chỉ giữ tin gần đây.
- **Trang tự báo.** Khi giá cũ từ 10 ngày làm việc, trang hiện dải "Giá cũ" kèm phiên cuối, và không còn chấm xanh cạnh phiên giao dịch.
- **Chưa có số đo T+1 và T+5 từ giá thật.** Phần đo còn ba lỗi đã biết, để sửa khi có nguồn giá mới: VN-Index chỉ được lấy lần đầu trong `daily_sync` nên tin sau ngày đó không đo được; mã mới nằm chung lô với mã cũ chỉ nhận vài ngày giá; và việc ghi kết quả vỡ khi có hơn 1.213 liên kết tin và mã.

## Vấn đề

Khi một nền tảng gắn mã cổ phiếu vào bản tin, người đọc mặc định rằng bản tin nói về công ty đó. Nếu gắn sai, người đọc bị dẫn sang công ty không liên quan, và các con số phản ứng giá đi kèm cũng sai theo.

## Trong web có gì

| Trang | Nội dung |
|---|---|
| Tổng quan | Chỉ số, độ rộng thị trường, bản đồ nhiệt theo ngành |
| Cổ phiếu | Danh sách mã, lọc theo sàn, ngành và mức biến động |
| Chi tiết mã | Biểu đồ nến, thông tin mã, tin liên quan |
| Tin tức | Tin RSS từ VnExpress và VnEconomy, mã liên quan và từ nào trong tin khiến mã đó được gắn, biến động T+1 và T+5 |
| Kiểm thử chiến lược | Mua và nắm giữ, DCA, giao cắt SMA, hồi quy RSI; có phí, thuế và lô 100 cổ phiếu |
| Tài khoản | Danh mục và giao dịch mô phỏng |

## AI trong sản phẩm

- Gemini hoặc OpenRouter giải thích một mã, một chỉ số hoặc một bản tin khi người dùng bấm vào. Không có key thì giao diện ẩn phần này. Model lỗi thì web ghi "AI không trả lời", không hiện đoạn viết sẵn thay thế.
- Giới hạn: 20 lượt mỗi phút một người, 200 lượt mỗi ngày cho cả web, mỗi câu tối đa 1.000 ký tự. Số lượt đếm trong bộ nhớ nên mất khi máy chủ khởi động lại. Địa chỉ người dùng giả được, và một người có thể dùng hết lượt chung trong ngày, nên khi có key thật cần đặt thêm hạn mức chi ở trang nhà cung cấp.
- Việc gắn mã và chấm sắc thái tin dùng quy tắc và từ điển, không phải mô hình AI, và giao diện không ghi là AI.

## Cách làm việc với AI khi viết code

- [`CLAUDE.md`](CLAUDE.md) và [`AGENTS.md`](AGENTS.md): bối cảnh và quy tắc cho agent, ví dụ không bịa dữ liệu và không ghi "thời gian thực" khi không đúng.
- [`.claude/agents`](.claude/agents): ba vai mechanic, builder, reviewer.
- [`docs/REDESIGN_PLAN.md`](docs/REDESIGN_PLAN.md): kế hoạch chia thành task có điều kiện hoàn thành. Mã task có trong commit, ví dụ `FE-13`.
- [`docs/backend-log.md`](docs/backend-log.md): nhật ký từng việc backend và cách kiểm tra.

## Lỗi gắn nhầm mã

Một tin về Nvidia từng bị gắn với CEO, LAI và TRA. Mình viết lại thuật toán và so ba phiên bản trên 76 tiêu đề gán nhãn tay, với danh mục 30 mã (27 mã thật, 3 mã tự đặt để thử):

| Phiên bản | Liên kết sai / liên kết đã gắn | Precision | Recall |
|---|---:|---:|---:|
| v0, so khớp đơn giản | 10 / 52 | 0,808 | 0,808 |
| v1, bản đã chạy trước khi sửa | 4 / 43 | 0,907 | 0,750 |
| v2, bản hiện tại | 1 / 43 | 0,977 | 0,808 |

**Các số này không đại diện cho bản chạy thật.** Danh mục thật có khoảng 1.500 mã. Bộ thử không có HCM, SJC, BOT, API, nên không thấy một lỗi phát hiện ngày 29/12/2026: "TP HCM", "giá vàng SJC", "dự án BOT" bị gắn vào ba công ty cùng tên, và "Thành phố Hồ Chí Minh" bị gắn vào HCM và HDB. Đã sửa bằng hai quy tắc:

- Mã trùng với từ thường chỉ được nhận khi câu nói rõ đó là cổ phiếu, ví dụ "cổ phiếu HCM", "mã HCM", "(HOSE: HCM)".
- Tên tỉnh, thành phố không được dùng làm tên công ty.

Sau khi sửa, 76 tiêu đề vẫn cho đúng các số trong bảng, và 24 câu thử tự viết về mã trùng từ đều đúng. Đó là câu dùng để sửa nên không phải phép đo. **Chưa đo trên tiêu đề thật có mã trùng từ.** Biết trước còn hai chỗ yếu: "SSI, HCM và VCI dẫn đầu" bỏ sót HCM vì không có chữ "cổ phiếu", còn "Cổ phiếu TOP đầu ngành" vẫn gắn nhầm mã TOP. Danh sách mã trùng từ do AI soạn, chưa đối chiếu với danh mục của sở.

Chênh lệch giữa v1 và v2 theo từng tiêu đề chưa đạt mức ý nghĩa thống kê (McNemar p = 0,070), vì bộ dữ liệu còn nhỏ. Tính lại bằng `python docs/paper/eval_linking.py`. Bài viết đầy đủ: [docs/paper/paper.md](docs/paper/paper.md).

## Chạy thử

Cần Docker.

```bash
git clone https://github.com/123456789Huy57/FinSight.git
cd FinSight
cp .env.example .env
docker compose up --build
```

- Web: http://localhost:3000
- API docs: http://localhost:8000/docs

Mặc định app dùng dữ liệu minh hoạ (`MARKET_PROVIDER=csv`). Muốn dùng giá thật từ Vnstock, xem [backend/VNSTOCK_SETUP.md](backend/VNSTOCK_SETUP.md).

### Chạy không cần Docker

Cần Python 3.12, Node.js 20 và PostgreSQL 16.

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate   # Windows: .\venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env                            # sửa DATABASE_URL cho đúng máy
alembic upgrade head
python -m scripts.seed
python -m scripts.backfill --years 5
uvicorn main:app --reload --port 8000

# Worker, ở terminal thứ hai
python worker.py

# Frontend, ở terminal thứ ba
cd frontend
npm install
npm run dev
```

## Kiểm tra

```bash
cd backend && python -m pytest tests -q && ruff check .
cd frontend && npm test && npm run lint && npm run build
```

## Công nghệ

Next.js 16, TypeScript, Tailwind CSS v4, lightweight-charts. FastAPI, SQLAlchemy async, Alembic, PostgreSQL, Redis (tùy chọn). GitHub Actions chạy test và lấy tin mỗi ngày làm việc.

## Biến môi trường

| Biến | Mô tả | Bắt buộc |
|---|---|---|
| `GEMINI_API_KEY` | Key Gemini cho phần giải thích; được ưu tiên nếu có | Không |
| `OPENROUTER_API_KEY` | Key [OpenRouter](https://openrouter.ai), dùng khi không có key Gemini | Không. Thiếu cả hai thì giao diện ẩn phần AI |
| `BACKEND_API_URL` | Backend upstream cho Next.js proxy; unified Docker mặc định dùng localhost nội bộ | Không |
| `DATABASE_URL` | Chuỗi kết nối PostgreSQL async | Không khi chạy bằng Compose |
| `REDIS_URL` | Redis URL; readiness kiểm tra nếu được cấu hình | Không |
| `MARKET_PROVIDER` | `csv` (mặc định cho demo local) hoặc `vnstock` (provider thật; xem `backend/VNSTOCK_SETUP.md`) | Không |
| `NEWS_FEED_ENABLED` | `true` bật RSS VnExpress/VnEconomy cho API và worker; tắt bằng `false` | Không |
| `JWT_SECRET` | Secret ký access token; production phải dùng chuỗi ngẫu nhiên riêng | Có ở production |
| `VNSTOCK_API_KEY` | Key Community; chỉ đặt trong môi trường backend worker, không đặt ở frontend hay public web service | Tùy chọn |
| `INSTALL_VNSTOCK` | Đặt `true` để cài gói Vnstock vào image Docker cục bộ | Không |
| `VNSTOCK_SYMBOLS` | `ALL` lấy danh mục HOSE/HNX/UPCOM; có thể dùng danh sách mã để giới hạn | Không |
| `VNSTOCK_REQUEST_DELAY_SECONDS` | Khoảng nghỉ giữa các lần lấy lịch sử cổ phiếu (mặc định 6 giây) | Không |

## Triển khai và dữ liệu

- [docs/FREE_DAILY_DEPLOYMENT.md](docs/FREE_DAILY_DEPLOYMENT.md): bản miễn phí, lấy tin một lần mỗi ngày làm việc.
- [docs/production-operations.md](docs/production-operations.md): bản có worker riêng, sao lưu, giám sát, và ghi chú về quyền dùng dữ liệu Vnstock.
- [docs/market-data-architecture.md](docs/market-data-architecture.md): cách lấy và lưu dữ liệu giá.
- Khi nguồn giá lỗi, app báo lỗi hoặc báo dữ liệu cũ, không tự thay bằng dữ liệu minh hoạ. Tin tức giữ tên nhà xuất bản và link gốc.
