# Tiến độ dự án — Life Planner

> Cập nhật ngày: `2026-11-27`
> Tham khảo kiến trúc và các quyết định thiết kế tại [DECISION_LOG.md](DECISION_LOG.md).

---

## Tổng quan nhanh

- **Trạng thái chung:** Bản v1 đã chạy được đầu-cuối trên máy cá nhân (`uv run pytest`: **15/15 passed**, `uv run ruff check app tests`: **sạch**, `npm run check`: **0 lỗi**, `frontend/dist/` đã build).
- **Cấu hình môi trường:** Đã tạo `backend/.env` với `GEMINI_API_KEY`. *(Lưu ý: `APP_PASSWORD` và `SECRET_KEY` chưa được đặt trong `.env` nên hiện vẫn dùng giá trị mặc định trong `backend/app/config.py`.)*
- **Deploy & Push thực tế:** Đang **pending** theo quyết định của chủ dự án.

---

## 1. Các giai đoạn đã hoàn thành

- [x] **Giai đoạn 1 — Khung dự án, DB & Xác thực:** 1 tiến trình FastAPI phục vụ cả `/api` và SPA build (`main.py`); SQLite chế độ WAL + Foreign Keys với 14 bảng ORM (`models.py`); đăng nhập 1 mật khẩu bằng cookie ký `itsdangerous` + chống dò mật khẩu theo IP (`auth.py`).
- [x] **Giai đoạn 2 — Lập lịch, Mục tiêu & Âm lịch:** 4 chế độ xem Lịch (`Calendar.svelte`); khung giờ lặp chuẩn RFC 5545 RRULE + tick từng ngày + xoá 1 lần (`events.py`, `recurrence.py`); thuật toán Âm lịch Hồ Ngọc Đức UTC+7 (`lunar.py`); mục tiêu 4 kỳ Ngày/Tuần/Tháng/Năm (`goals.py`, `periods.py`); bảng điều khiển "Hôm nay" (`today.py`, `Today.svelte`).
- [x] **Giai đoạn 3 — Gym & Chỉ số cơ thể:** Seed 54 bài tập chia 11 nhóm cơ song ngữ (`exercise_library.py`); giáo án bảo toàn ID khi sửa (`gym.py`, `Programs.svelte`); ghi buổi tập + gợi ý lần trước + đổi bài (Swap) + đồng hồ nghỉ + % đúng giáo án (`Workout.svelte`); thống kê tuần + volume nhóm cơ + cảnh báo thông minh + Double Progression + Epley 1RM (`gym_analytics.py`, `Progress.svelte`); theo dõi cân nặng & vòng eo (`body.py`, `BodyCard.svelte`).
- [x] **Giai đoạn 4 — AI Coach, Nhắc việc nền, Đồng bộ & Cài đặt:** LLM provider trung gian Gemini + OpenAI-compatible (`llm.py`, `ai.py`, `Coach.svelte`); vòng lặp nhắc việc nền 30s + Web Push VAPID + `ReminderLog` chống trùng + Service Worker (`reminders.py`, `push.py`, `sw.ts`); xuất feed `.ics` bảo vệ bằng token HMAC (`ics.py`); sao lưu SQLite online + song ngữ Việt/Anh + giao diện sáng/tối (`settings.py`, `messages.ts`, `app.css`).
- [x] **Giai đoạn 5 — Kiểm thử tự động & Rà soát UX:** Viết và chạy 15 test tự động backend, kiểm tra lint/type-check, kiểm tra headless E2E v1 và rà soát toàn bộ va chạm UX thực tế.

---

## 2. Chi tiết từng Feature

### 2.1. Các phần đã xong & dùng ổn định

- [x] **Xác thực 1 người dùng (`auth.py`, `routers/auth.py`, `Login.svelte`):** Kiểm tra mật khẩu constant-time, cookie `httpOnly` hạn 30 ngày, khoá IP 15 phút khi sai 10 lần + delay 1s/lần sai, chặn toàn bộ endpoint trừ `/api/health`, `/api/auth/*`, `/api/calendar.ics`.
- [x] **Thuật toán Âm lịch Việt Nam (`services/lunar.py`):** Chuyển đổi Dương ↔ Âm theo UTC+7, xử lý đúng tháng nhuận và ngày 30 tháng thiếu (lùi về 29), đã test qua Tết 2023–2027 và tháng nhuận 2025.
- [x] **Mục tiêu 4 kỳ cốt lõi (`routers/goals.py`, `Goals.svelte`):** Tạo/sửa/xoá mục tiêu Ngày/Tuần/Tháng/Năm, kiểu checkbox hoặc đo bằng số (thanh tiến độ %, cộng nhanh, tự chuyển `done` khi đạt chỉ tiêu), liên kết mục tiêu cha-con (`parent_id`).
- [x] **Thống kê tuần & 1RM (`services/gym_analytics.py`, `Progress.svelte`):** Đếm số buổi/mục tiêu, tổng khối lượng kg, % đúng giáo án TB, biểu đồ 8 tuần, số set theo nhóm cơ (nhóm phụ 0.5 set) so với ngưỡng 10–20 set/tuần, cảnh báo thiếu buổi/thiếu volume/quá tải đúng ngữ cảnh, biểu đồ 1RM công thức Epley (tự bỏ bài bodyweight 0kg).
- [x] **Đồng bộ Google / Apple Calendar 1 chiều (`routers/ics.py`):** Xuất chuẩn RFC 5545 (`RRULE`, `EXDATE`, `VALARM`, mở rộng ngày âm lịch 3 năm tới), bảo vệ bằng token HMAC sinh từ `SECRET_KEY`.
- [x] **Sao lưu dữ liệu online (`routers/settings.py`):** Tải file `.db` nhất quán qua `sqlite3.backup()` ngay khi server đang chạy.
- [x] **Cài đặt, Song ngữ & Giao diện PWA (`Settings.svelte`, `messages.ts`, `app.css`, `vite.config.ts`):** Đủ 100% từ điển Việt/Anh, đổi ngôn ngữ, chọn provider/model LLM lấy trực tiếp từ API, tự theo Dark/Light mode hệ thống, precache app shell offline.
- [x] **Lưu lịch sử AI (`AiNote` trong `routers/ai.py`):** Lưu mọi câu trả lời phân tích, giáo án nháp, gợi ý bài tập kèm tên model & thời gian để xem lại miễn phí.

---

### 2.2. Các phần chưa xong / Còn cần xử lý chi tiết

#### A. AI Coach (đã có API key, chưa nghiệm thu thực tế)
- [ ] **Chạy thử và tinh chỉnh 3 tính năng AI với Gemini API thật** (`backend/app/routers/ai.py`, `backend/app/services/llm.py`, `frontend/src/pages/gym/Coach.svelte`)
  - **Cần làm gì:**
    1. Chạy thử thực tế cả 3 endpoint với `GEMINI_API_KEY` mới thiết lập: Phân tích năng lực (`POST /api/ai/gym/analyze`), Đề xuất giáo án (`POST /api/ai/gym/program`), Gợi ý bài tập (`POST /api/ai/gym/exercises`).
    2. Bổ sung ô nhập `notes` cho form "Gợi ý bài tập theo nhóm cơ" trên `Coach.svelte` (backend `ExercisesRequest` đã có sẵn trường `notes`, nhưng UI hiện chỉ gửi `{ muscle }`).
    3. Khi bấm "Lưu thành giáo án" từ bản nháp AI, mở sang trình chỉnh sửa `Programs.svelte` (hoặc cho phép chỉnh sửa trước/ngay sau khi lưu) để người dùng tự điền tạ/gắn thứ/bù các bài bị lọc bỏ (`unknown`).
  - **Lưu ý:**
    - Hiện `training_snapshot()` chỉ gửi xu hướng 1RM (`e1rm_trends`) của các bài có `is_compound=True`; nếu người dùng chủ yếu tập máy/isolation thì AI sẽ thiếu lịch sử tăng tiến của nhóm bài đó (chỉ thấy `last_sets` nếu nằm trong giáo án hiện tại).
    - Kiểm tra cách model trả JSON với model mặc định `gemini-2.5-flash` và khả năng parse `_extract_json()`.

#### B. Lập lịch, Trang Hôm nay & Ngày quan trọng (va chạm UX)
- [ ] **Chia cột cho sự kiện trùng giờ trên Lịch Ngày/Tuần** (`frontend/src/pages/Calendar.svelte`)
  - **Cần làm gì:** Tính các cụm sự kiện giao nhau về mặt thời gian trong ngày và chia chiều rộng (`width` / `left`) theo số cột song song thay vì đặt tất cả `left: 3px; right: 3px`.
  - **Lưu ý:** Trên màn hình điện thoại (`<= 760px`), chế độ Tuần có 7 cột vốn đã hẹp (~45px/cột), cần thiết kế khéo (hoặc có gợi ý chuyển sang chế độ Ngày khi cột quá chật) để không bị vỡ chữ.
- [ ] **Sửa riêng 1 lần lặp trong chuỗi sự kiện** (`frontend/src/components/EventForm.svelte`, `backend/app/routers/events.py`)
  - **Cần làm gì:** Hiện mới chỉ xoá được 1 lần (`skip_dates`); bấm Sửa sẽ đổi toàn bộ chuỗi. Cần thêm tuỳ chọn "Chỉ sửa lần này" (tự động gọi skip cho ngày cũ và tạo một sự kiện lẻ mới với thông tin đã sửa).
  - **Lưu ý:** Nếu lần lặp đó đã được tick `done` trước khi tách, nên giữ trạng thái hoàn thành tương ứng hoặc xử lý `ReminderLog` để không gửi nhắc trùng.
- [ ] **Lấy đúng khung giờ khi bấm vào khoảng trống trên Lịch** (`frontend/src/pages/Calendar.svelte`, `frontend/src/components/EventForm.svelte`)
  - **Cần làm gì:** Khi người dùng bấm vào một vị trí giờ cụ thể trong cột ngày (`daycol`), tính ra giờ tương ứng (làm tròn theo 30 phút hoặc 1 giờ) và truyền vào `EventForm` thay vì luôn mặc định `08:00–09:00`.
- [ ] **Nhập trực tiếp ngày Âm lịch cho Ngày quan trọng & Xem danh sách đầy đủ** (`frontend/src/components/DateForm.svelte`, `backend/app/routers/important_dates.py`, `frontend/src/pages/Calendar.svelte`)
  - **Cần làm gì:**
    1. Thêm chế độ chọn trực tiếp **Ngày / Tháng / Năm Âm lịch** (hoặc Ngày/Tháng Âm cho ngày lặp hằng năm) ngay trong `DateForm.svelte`, quy đổi sang Dương lịch qua `lunar_to_solar()` (expose thêm endpoint nhỏ nếu cần) để người dùng không phải tự tra lịch bên ngoài khi tạo ngày giỗ/Tết.
    2. Có chỗ xem toàn bộ danh sách ngày quan trọng (kể cả ngày không lặp ở các năm khác), không chỉ giới hạn trong năm đang xem.
  - **Lưu ý:** Giữ nguyên quy tắc tháng thiếu (ngày 30 âm tự lùi về 29) và làm rõ hành vi nếu người dùng chọn tháng nhuận.
- [ ] **Sửa highlight sự kiện qua đêm & tự làm mới giờ ở trang Hôm nay** (`frontend/src/pages/Today.svelte`)
  - **Cần làm gì:** Sửa điều kiện `class:now` đang so sánh chuỗi `hhmm(e.end) > now` (bị sai khi sự kiện kéo từ `23:00` hôm nay sang `01:00` hôm sau), đồng thời cập nhật biến `now` mỗi phút và cân nhắc thêm điều hướng lùi/tiến ngày ngay trên trang Hôm nay (API `/api/today?date=` đã hỗ trợ sẵn).

#### C. Mục tiêu theo kỳ (va chạm UX & phần Backend đã có nhưng UI thiếu)
- [ ] **Hoàn thiện thao tác trạng thái & chuyển kỳ cho Mục tiêu** (`frontend/src/components/GoalItem.svelte`, `frontend/src/pages/Goals.svelte`, `backend/app/routers/goals.py`)
  - **Cần làm gì:**
    1. Thêm nút đánh dấu ngưng/bỏ (`status = "dropped"` — backend & CSS đã có sẵn).
    2. Cho phép sửa trực tiếp `current_value` trong modal sửa mục tiêu, và làm rõ gợi ý có thể nhập số âm để trừ ở ô cộng nhanh.
    3. Khi bấm "Chuyển sang kỳ sau" (`carry-over`): xử lý trạng thái mục tiêu kỳ cũ (hoặc đánh dấu đã chuyển để tránh bấm nhầm tạo bản sao trùng) và giữ nguyên liên kết `parent_id` nếu hợp lệ.
    4. Bổ sung tuỳ chọn đổi ngày đầu tuần (`week_start`: Thứ 2 / Chủ nhật) hoặc dọn nhất quán giữa `settings_store.py`, `periods.py`, `gym_analytics.py` và `dates.ts`.

#### D. Gym & Chỉ số cơ thể (va chạm UX & phần Backend đã có nhưng UI thiếu)
- [ ] **Đồng hồ nghỉ giữa set chính xác khi khoá màn hình điện thoại** (`frontend/src/pages/gym/Workout.svelte`)
  - **Cần làm gì:** Thay cơ chế đếm lùi `rest.left -= 1` bằng lưu timestamp đích (`endAt = Date.now() + sec * 1000`) và tính `Math.ceil((endAt - Date.now()) / 1000)` theo mỗi tick / `visibilitychange`.
  - **Lưu ý:** Khi tắt màn hình điện thoại hoàn toàn, trình duyệt vẫn có thể chặn rung/âm thanh cho đến khi mở lại tab; cần cân nhắc phát âm báo nhẹ hoặc thông báo cục bộ nếu tab còn mở.
- [ ] **Xử lý giáo án trộn ngày cố định thứ & xoay vòng** (`backend/app/services/gym_analytics.py`, `frontend/src/pages/gym/Programs.svelte`)
  - **Cần làm gì:** Hiện `next_program_day()` chỉ cần thấy 1 ngày có `weekday != None` là xem mọi thứ chưa gắn như ngày nghỉ (bỏ qua hoàn toàn các ngày "Xoay vòng"). Cần hoặc chặn/cảnh báo rõ trên UI khi trộn, hoặc hỗ trợ xoay vòng các buổi không gắn thứ vào những ngày trống.
- [ ] **Tinh chỉnh gợi ý tăng tiến (Double Progression) & hiển thị sau buổi tập** (`backend/app/services/gym_analytics.py`, `frontend/src/pages/gym/Workout.svelte`, `Progress.svelte`)
  - **Cần làm gì:** Phân biệt lịch sử theo ngữ cảnh buổi tập (`program_day_id`) nếu cùng 1 bài xuất hiện ở nhiều ngày khác nhau với ngưỡng rep/tạ khác nhau (ví dụ Squat nặng 5×5 và Squat nhẹ 3×10), và hiển thị gợi ý tăng tiến ngay khi hoàn thành buổi tập thay vì phải chuyển sang tab Tiến độ.
  - **Lưu ý:** Vẫn phải tương thích với dữ liệu lịch sử từ buổi tự do (`program_day_id = None`) hoặc bài đã dùng tính năng Đổi bài (`swap`).
- [ ] **Mở các trường & API gym/body đã có ở Backend lên Frontend** (`Library.svelte`, `Programs.svelte`, `Workout.svelte`, `BodyCard.svelte`, `LineChart.svelte`)
  - **Cần làm gì:**
    - `Library.svelte`: Thêm nút Sửa bài tập (gọi `PUT /api/gym/exercises/{id}` đã có) và ô nhập/hiển thị `Exercise.notes`.
    - `Programs.svelte`: Thêm ô nhập `note` cho từng bài tập trong giáo án (`ProgramExercise.note`).
    - `Workout.svelte`: Thêm ô nhập `rpe` (1–10) cho từng set, ô ghi chú buổi tập (`WorkoutSession.note`), và nút "Xem thêm" cho lịch sử buổi tập (hiện đang cắt cứng 15 buổi gần nhất).
    - `BodyCard.svelte`: Thêm biểu đồ cho vòng eo (`waist_cm`) và ô nhập ghi chú (`BodyMetric.note`).
    - `LineChart.svelte`: Hỗ trợ chạm/nhấn trên điện thoại để xem tooltip điểm dữ liệu (hiện mới dùng `mouseenter`/`mouseleave`) và tránh cắt chữ ở điểm đầu/cuối.

#### E. Deploy HTTPS & Nghiệm thu Web Push (PENDING)
- [ ] **Deploy lên môi trường HTTPS & kiểm tra thông báo đẩy trên thiết bị thật** *(Đang pending theo yêu cầu chủ dự án)*
  - **Cần làm gì (khi bắt đầu deploy):**
    1. Chốt phương án deploy (Cloudflare Tunnel / Tailscale Serve / VPS + Caddy).
    2. Đặt `COOKIE_SECURE=true` trong `backend/.env`, chạy `uvicorn` với `--proxy-headers` để `request.base_url` (tạo link `.ics`) và IP client hoạt động đúng sau reverse proxy.
    3. Cài PWA lên iPhone ("Thêm vào Màn hình chính") và Android/Desktop, bật thông báo trong Cài đặt, bấm "Gửi thử thông báo" và kiểm tra nhắc lịch + nhắc ngày quan trọng lúc 08:00 chạy thật khi đóng app.

#### F. Bảo trì dài hạn & An toàn hệ thống
- [ ] **Hoàn thiện bảo mật `.env`, quản lý Git, Alembic & Hardening**
  - **Cần làm gì:**
    1. Bổ sung `APP_PASSWORD` và `SECRET_KEY` ngẫu nhiên mạnh vào `backend/.env` (hiện mới đặt `GEMINI_API_KEY`).
    2. ~~Xoá thư mục `backend/.git` rỗng và chạy `git init` ở thư mục gốc~~ → **Đã xong** (đã khởi tạo nhánh `main` tại `life-planner/` và thêm `.lavish/` vào `.gitignore`).
    3. Cài đặt **Alembic** trong `backend/` và tạo baseline migration trước bất kỳ thay đổi schema DB nào.
    4. Đọc đúng IP client khi đứng sau reverse proxy (chống brute-force IP trong `auth.py` không gộp chung thành `127.0.0.1`), và cân nhắc lưu vết khoá IP bền hơn thay vì chỉ trong RAM.
    5. Bổ sung unit test / E2E test cho toàn bộ các phần sửa UX mới.
