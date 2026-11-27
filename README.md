# Life Planner

Web app cá nhân (PWA) gồm **Lập lịch** (lịch ngày/tuần/tháng/năm, khung giờ lặp lại, nhắc việc, mục tiêu, ngày quan trọng – có âm lịch) và **Tập luyện** (giáo án, ghi buổi tập, theo dõi tuần, gợi ý tăng tiến, 1RM, phân tích bằng AI).

Các quyết định thiết kế: xem [`docs/DECISION_LOG.md`](docs/DECISION_LOG.md).

## Cấu trúc

```
backend/    FastAPI + SQLite (uv). API ở /api, đồng thời phục vụ frontend đã build.
frontend/   Svelte 5 + Vite + TypeScript, PWA (service worker tự viết ở src/sw.ts).
docs/       Nhật ký quyết định.
```

## Chạy lần đầu

Cần: Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 20+.

```bash
# 1. Cấu hình
cp backend/.env.example backend/.env
#    → sửa APP_PASSWORD, SECRET_KEY, GEMINI_API_KEY

# 2. Build giao diện
cd frontend && npm install && npm run build && cd ..

# 3. Chạy server (phục vụ cả API lẫn giao diện)
cd backend && uv sync && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Mở http://localhost:8000 và đăng nhập bằng `APP_PASSWORD`.

Dữ liệu nằm trong `backend/data/` (file `life_planner.db` + khoá VAPID cho thông báo). **Sao lưu = copy thư mục này.**

## Phát triển

```bash
cd backend && uv run fastapi dev app/main.py     # API ở :8000 (tự reload)
cd frontend && npm run dev                       # giao diện ở :5173, /api được proxy sang :8000
```

Kiểm tra:

```bash
cd backend && uv run pytest && uv run ruff check app tests
cd frontend && npm run check && npm run build
```

## Dùng trên điện thoại + thông báo nhắc việc

Thông báo đẩy (Web Push) và cài app lên màn hình chính **bắt buộc HTTPS**. Hai cách đơn giản:

- **Cloudflare Tunnel** hoặc **Tailscale (Funnel/Serve)** từ máy ở nhà → có ngay địa chỉ HTTPS, không cần mở port.
- **VPS + tên miền** với Caddy làm reverse proxy (tự cấp HTTPS).

Khi chạy sau HTTPS, đặt `COOKIE_SECURE=true` trong `.env`. Sau đó vào **Cài đặt → Thông báo** trên từng thiết bị để bật nhắc việc. Trên iPhone phải "Thêm vào Màn hình chính" rồi mở app từ đó mới bật được thông báo.

## AI

Mặc định dùng Google Gemini (`GEMINI_API_KEY`). Có thể dùng bất kỳ dịch vụ tương thích OpenAI (OpenAI, OpenRouter, Ollama…) qua `OPENAI_BASE_URL` + `OPENAI_API_KEY`. Chọn nhà cung cấp và model trong **Cài đặt** (danh sách model lấy trực tiếp từ API). Mọi câu trả lời AI được lưu lại để xem lại mà không tốn thêm phí.
