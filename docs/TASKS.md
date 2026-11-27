# Kế hoạch công việc phiên tiếp theo — Life Planner

> Ngày lập: `2026-11-27`
> Trọng tâm phiên tiếp theo: **Sửa toàn bộ va chạm UX + Bảo trì dài hạn** *(và kiểm chứng AI Coach với API key đã cấu hình trong `backend/.env`)*.
> **Lưu ý:** Việc **Deploy HTTPS & nghiệm thu Web Push trên thiết bị thật đang PENDING** theo quyết định của chủ dự án.

---

## 0. Việc cần kiểm tra đầu phiên (Liên quan đến `backend/.env`)

- [ ] **Kiểm tra đủ biến bảo mật trong `backend/.env`:** Hiện `backend/.env` đã có `GEMINI_API_KEY`, cần nhắc/kiểm tra bổ sung `APP_PASSWORD` và `SECRET_KEY` (khác giá trị mặc định `changeme` / `dev-secret-change-me`).
- [ ] **Chạy test thực tế 3 luồng AI Coach với Gemini API thật:**
  - `POST /api/ai/gym/analyze` (Phân tích năng lực 4 tuần)
  - `POST /api/ai/gym/program` (Đề xuất giáo án + kiểm tra lọc bài `unknown`)
  - `POST /api/ai/gym/exercises` (Gợi ý bài tập theo nhóm cơ)

---

## 1. Sửa toàn bộ va chạm UX (Frontend + điều chỉnh nhỏ Backend)

### 1.1. Lịch, Khung giờ, Ngày quan trọng & Trang Hôm nay
- [ ] **Chia cột cho sự kiện trùng giờ trên Lịch Ngày/Tuần** (`frontend/src/pages/Calendar.svelte`)
  - Tính cụm sự kiện giao nhau trong ngày và chia `left` / `width` theo cột song song để không bị đè khuất.
  - Rà soát hiển thị view Tuần trên màn hình điện thoại (`<= 760px`) khi có nhiều sự kiện cạnh nhau.
- [ ] **Bấm vào khung giờ trống trên Lịch lấy đúng giờ đó** (`frontend/src/pages/Calendar.svelte`, `frontend/src/components/EventForm.svelte`)
  - Khi bấm vào vùng trống trong `daycol`, truyền giờ bắt đầu/kết thúc (mặc định +1 tiếng) vào `EventForm`.
- [ ] **Hỗ trợ "Chỉ sửa lần này" cho sự kiện lặp** (`frontend/src/components/EventForm.svelte`, `backend/app/routers/events.py`)
  - Cho phép tách 1 lần lặp để sửa riêng giờ/tiêu đề/ghi chú (skip ngày đó ở chuỗi gốc + tạo sự kiện lẻ mới, giữ hợp lý trạng thái `done`).
- [ ] **Cho phép nhập trực tiếp ngày Âm lịch & Xem đủ danh sách Ngày quan trọng** (`frontend/src/components/DateForm.svelte`, `backend/app/routers/important_dates.py`, `frontend/src/pages/Calendar.svelte`)
  - Thêm chế độ chọn ngày/tháng (và năm nếu cần) theo Âm lịch rồi tự quy đổi sang Dương lịch bằng `lunar_to_solar()`.
  - Bổ sung nơi xem tất cả ngày quan trọng (kể cả ngày không lặp ở năm khác).
- [ ] **Sửa highlight sự kiện qua đêm & cập nhật giờ ở Trang Hôm nay** (`frontend/src/pages/Today.svelte`)
  - Sửa logic `class:now` với sự kiện kéo từ tối hôm nay sang sáng hôm sau (`23:00–01:00`).
  - Cập nhật đồng hồ `now` định kỳ mỗi phút; cân nhắc thêm nút xem nhanh ngày hôm qua / ngày mai.

### 1.2. Mục tiêu theo kỳ
- [ ] **Mở đủ thao tác cho Mục tiêu** (`frontend/src/components/GoalItem.svelte`, `frontend/src/pages/Goals.svelte`, `backend/app/routers/goals.py`)
  - Thêm nút đánh dấu ngưng/bỏ (`status = "dropped"`).
  - Cho phép sửa trực tiếp `current_value` trong modal sửa; gợi ý rõ cách cộng/trừ nhanh ở ô nhập số.
  - Hoàn thiện luồng `carry-over` ("Chuyển sang kỳ sau"): tránh tạo trùng nhiều lần khi bấm liên tiếp, xử lý trạng thái mục tiêu cũ, và giữ `parent_id` nếu hợp lệ.
  - Xem xét hỗ trợ đổi ngày đầu tuần (`week_start`: Thứ 2 / Chủ nhật) đồng bộ ở `settings_store.py`, `periods.py`, `gym_analytics.py` và `dates.ts` (hoặc khoá rõ nếu giữ cố định Thứ 2).

### 1.3. Gym, Theo dõi cơ thể & AI Coach
- [ ] **Sửa đồng hồ nghỉ giữa set theo timestamp thực (`Date.now()`)** (`frontend/src/pages/gym/Workout.svelte`)
  - Thay bộ đếm `left -= 1` bằng `endAt = Date.now() + sec * 1000` để không bị sai/trễ giờ khi khoá màn hình điện thoại ở phòng tập.
- [ ] **Xử lý giáo án trộn ngày cố định thứ và ngày xoay vòng** (`backend/app/services/gym_analytics.py`, `frontend/src/pages/gym/Programs.svelte`)
  - Hoặc chặn/cảnh báo rõ trên UI không trộn hai kiểu, hoặc hỗ trợ xoay vòng các buổi chưa gắn thứ vào các ngày trống trong tuần.
- [ ] **Tinh chỉnh gợi ý tăng tiến theo đúng ngữ cảnh buổi tập** (`backend/app/services/gym_analytics.py`, `frontend/src/pages/gym/Workout.svelte`)
  - Tách lịch sử ở `_recent_sets_for()` theo `program_day_id` nếu cùng 1 bài nằm ở nhiều buổi khác nhau trong giáo án (giữ fallback cho buổi tự do/đổi bài).
  - Hiển thị gợi ý tăng tiến ngay sau khi kết thúc buổi tập (ngoài tab Tiến độ) để người dùng áp dụng luôn.
- [ ] **Đưa các trường Backend đã có lên UI:**
  - `Library.svelte`: Nút Sửa bài tập (`PUT /api/gym/exercises/{id}`) + nhập/hiển thị `Exercise.notes`.
  - `Programs.svelte`: Ô nhập `note` cho từng bài trong giáo án (`ProgramExercise.note`).
  - `Workout.svelte`: Ô nhập `rpe` (1–10) cho từng set, ô ghi chú buổi tập (`WorkoutSession.note`), nút tải thêm lịch sử buổi tập (> 15 buổi).
  - `BodyCard.svelte`: Biểu đồ đường cho vòng eo (`waist_cm`) + ô nhập `note` (`BodyMetric.note`).
  - `LineChart.svelte`: Hỗ trợ chạm/click trên điện thoại để xem tooltip giá trị từng điểm, và căn lề tooltip không bị cắt ở điểm đầu/cuối.
  - `Coach.svelte`: Ô nhập `notes` cho tính năng Gợi ý bài tập theo nhóm cơ + mở bản nháp giáo án AI trong trình sửa `Programs.svelte` trước khi lưu.

---

## 2. Bảo trì dài hạn

- [ ] **Thiết lập Alembic migration cho Database (`backend/`):**
  - Thêm `alembic` vào `backend/pyproject.toml`, khởi tạo cấu hình trỏ tới `settings.db_url` và `Base.metadata`.
  - Tạo revision baseline khớp với 14 bảng hiện tại để mọi thay đổi cột về sau không làm mất dữ liệu SQLite đang dùng.
- [x] **Chuẩn hoá Git cho toàn bộ repo:**
  - Đã xoá `backend/.git` rỗng (theo xác nhận của chủ dự án), `git init -b main` ở gốc `life-planner/`, thêm `.lavish/` vào `.gitignore`, tạo repo GitHub `life-planner` và push lên `main`.
- [ ] **Hardening cấu hình server & proxy:**
  - Cập nhật lấy IP client an toàn khi chạy sau reverse proxy (cho bộ đếm chống brute-force trong `auth.py`) và cân nhắc lưu lịch sử khoá IP bền hơn nếu cần.
  - Đảm bảo tài liệu/lệnh chạy production có `--proxy-headers` để URL `.ics` và cookie hoạt động chuẩn sau HTTPS proxy.
- [ ] **Bổ sung test & kiểm tra chất lượng toàn diện:**
  - Viết thêm test trong `backend/tests/` cho các phần logic sửa mới (sửa 1 lần lặp, quy đổi ngày âm từ API nếu thêm, tăng tiến theo `program_day_id`, trộn ngày cố định/xoay vòng).
  - Chạy lại toàn bộ pipeline kiểm tra sau khi sửa xong:
    - `cd backend && uv run pytest && uv run ruff check app tests`
    - `cd frontend && npm run check && npm run build`
  - Chạy kiểm tra E2E trên trình duyệt (máy tính + màn hình điện thoại) xác nhận không lỗi console và xử lý xong các va chạm UX.

---

## 3. Việc đang PENDING (Không thực hiện ở phiên tới trừ khi có yêu cầu mới)

- [ ] **Deploy HTTPS ra Internet** (Cloudflare Tunnel / Tailscale / VPS + Caddy, đặt `COOKIE_SECURE=true`).
- [ ] **Nghiệm thu Web Push trên thiết bị thật** (cài PWA lên iPhone/Android, bật nhận thông báo, kiểm tra nhắc lịch và nhắc ngày quan trọng lúc 08:00 khi đóng app).
