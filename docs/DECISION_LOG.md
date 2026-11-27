# Nhật ký quyết định — Life Planner

> File này ghi lại các quyết định quan trọng. Khi đổi ý, sửa file này trước rồi mới sửa code.
> Mỗi lần chốt thêm điều gì, ghi kèm ngày.

## 1. Tổng quan app

Web app cá nhân, gồm 2 phần chính (các phần khác thêm sau):

1. **Lập lịch** — lịch ngày/tuần/tháng/năm, mục tiêu theo kỳ, khung giờ có nhắc, ngày quan trọng.
2. **Cá nhân hoá tập luyện (gym)** — nhập giáo án, ghi buổi tập, theo dõi, gợi ý tăng tiến, phân tích bằng LLM.

## 2. Đã chốt với chủ dự án (2026-11-27)

| # | Câu hỏi | Quyết định |
|---|---------|------------|
| 1 | App chạy trên thiết bị nào? | **Web app PWA** — chạy trên trình duyệt, cài được lên điện thoại và máy tính như app thật, có thông báo nhắc lịch. |
| 2 | Dữ liệu lưu ở đâu? | **Server riêng + đồng bộ** — có backend + database; mọi thiết bị dùng chung dữ liệu; API key LLM chỉ nằm ở server. |
| 3 | Ngôn ngữ giao diện | **Cả hai (Tiếng Việt / English)**, chuyển đổi trong Cài đặt, mặc định Tiếng Việt. |
| 4 | Số người dùng | **Chỉ một người** — đăng nhập bằng 1 mật khẩu, không có hệ thống tài khoản. |
| 5 | Giao diện | Sáng sủa, đơn giản, không màu mè nhưng đẹp. |
| 6 | Ngôn ngữ lập trình | Không giới hạn — ưu tiên chạy nhanh, hiệu quả. |
| 7 | LLM | Có tuỳ chọn chọn model tuỳ ý; hiện tại dùng **API key Gemini**. |

## 3. Phạm vi tính năng bản đầu (v1)

### 3.1 Lập lịch
- Xem lịch theo **ngày / tuần / tháng / năm**.
- **Khung giờ trong ngày** (vd 8–9h học bài), có thể **lặp lại** (hằng ngày, các ngày trong tuần…), tick đã làm.
- **Nhắc việc**: đến giờ (hoặc trước X phút) app gửi thông báo, kể cả khi đã đóng app.
- **Mục tiêu** theo ngày / tuần / tháng / năm: dạng tick xong/chưa hoặc dạng có số đo (vd đọc 300 trang), có thanh tiến độ.
- **Ngày quan trọng** trong năm: đánh dấu + ghi chú, tuỳ chọn lặp hằng năm, tuỳ chọn nhắc trước N ngày.
- Trang **Hôm nay**: gom lịch, mục tiêu và buổi tập của ngày.

### 3.2 Gym
- **Thư viện bài tập** có sẵn, chia theo nhóm cơ (ngực, lưng, vai, tay trước, tay sau, cẳng tay, đùi trước, đùi sau, mông, bắp chân, bụng), tên Việt + Anh; tự thêm bài được.
- **Giáo án**: nhiều buổi (vd Push/Pull/Legs), mỗi bài có số set, khoảng rep (vd 8–12), mức tạ, thời gian nghỉ. Buổi có thể gắn thứ cố định hoặc tập xoay vòng. Chỉ 1 giáo án đang dùng.
- **Ghi buổi tập**: mở buổi hôm nay → danh sách set theo giáo án → nhập rep/tạ thực tế, tick từng set; thêm bài ngoài giáo án được.
- **Kiểm tra đúng giáo án**: % set đạt mục tiêu, bài bị bỏ, bài tập thêm.
- **Theo dõi tuần**: số buổi đã tập so với mục tiêu, số set mỗi nhóm cơ (khuyến nghị 10–20 set/tuần), cảnh báo nhóm cơ tập thiếu/thừa.
- **Kế hoạch tăng tiến** (tính bằng quy tắc, không cần LLM) — xem mục 4.
- **Theo dõi sức mạnh**: 1RM ước tính theo thời gian cho từng bài.
- **Dùng LLM** cho: phân tích năng lực, đề xuất giáo án mới, gợi ý bài tập cho nhóm cơ (bản không cần LLM: lọc từ thư viện).

### 3.3 Cài đặt
- Đổi ngôn ngữ, chọn nhà cung cấp + model LLM (lấy danh sách model trực tiếp từ API), bật/tắt thông báo trên thiết bị.

## 4. Quyết định kỹ thuật (agent đề xuất, có thể đổi)

| Chủ đề | Lựa chọn | Lý do |
|--------|----------|-------|
| Backend | **Python 3.12 + FastAPI**, quản lý gói bằng **uv** | Nhanh, gọn, hệ sinh thái LLM tốt, dễ bảo trì. |
| Database | **SQLite** (chế độ WAL) qua **SQLAlchemy 2** | 1 người dùng → SQLite đủ nhanh, backup chỉ là copy 1 file. Đổi sang Postgres sau chỉ cần đổi `DATABASE_URL`. |
| Frontend | **Svelte 5 + Vite + TypeScript** (SPA) | Bundle nhỏ, chạy nhanh trên điện thoại, code ngắn gọn. |
| PWA | `vite-plugin-pwa` (chế độ `injectManifest`) + service worker tự viết | Cần service worker riêng để nhận thông báo đẩy. |
| Nhắc lịch | **Web Push (VAPID)** gửi từ server; vòng lặp nền kiểm tra mỗi 30 giây; bảng nhật ký để không gửi trùng | Nhắc được cả khi app đã đóng. Khoá VAPID tự sinh lần chạy đầu, lưu trong `backend/data/`. |
| Lặp lịch | Chuỗi **RRULE** chuẩn iCalendar (vd `FREQ=WEEKLY;BYDAY=MO,WE,FR`) | Chuẩn chung, thư viện `dateutil` xử lý sẵn. |
| Múi giờ | Lưu giờ **địa phương** + cấu hình `TIMEZONE` (mặc định `Asia/Ho_Chi_Minh`) | Đơn giản cho 1 người ở 1 múi giờ. |
| Xác thực | Mật khẩu trong `.env` → cookie phiên ký bằng `itsdangerous` (httpOnly, 30 ngày) | Đủ an toàn cho 1 người, không cần bảng user. |
| LLM | Lớp trung gian `LLMProvider`: **Gemini** (mặc định) + **OpenAI-compatible** (dùng được OpenAI, OpenRouter, Ollama…). Gọi REST trực tiếp bằng `httpx`. | Đáp ứng "chọn model tuỳ ý", ít phụ thuộc thư viện. |
| Phân tích gym | Tính toán bằng quy tắc ở server; LLM chỉ nhận bản tóm tắt dữ liệu để phân tích sâu | Nhanh, miễn phí, chạy cả khi không có LLM. |
| Tăng tiến | **Double progression**: mọi set đạt rep tối đa ở mức tạ mục tiêu → tăng tạ (+2.5 kg thân trên / +5 kg thân dưới); đạt rep tối thiểu → tăng rep; trượt 2 buổi liên tiếp → giảm tạ ~10% | Phương pháp phổ biến, dễ hiểu. |
| 1RM ước tính | Công thức **Epley**: `tạ × (1 + rep/30)` | Phổ biến, đủ chính xác với rep thấp–trung bình. |
| Giao diện | Nền sáng, 1 màu nhấn, font hệ thống, nhiều khoảng trắng, tự theo chế độ tối của máy | Theo yêu cầu "đơn giản nhưng đẹp". |
| Triển khai | 1 tiến trình: FastAPI phục vụ cả API (`/api`) và file frontend đã build | Dễ chạy, dễ deploy. |

## 5. Câu hỏi mở — agent tự chốt tạm (2026-11-27), chủ dự án có thể đổi

| # | Câu hỏi | Chốt tạm | Ghi chú |
|---|---------|----------|---------|
| 1 | Deploy ở đâu? | **Chưa chốt — cần chủ dự án quyết.** | README hướng dẫn cả Cloudflare Tunnel/Tailscale (máy nhà) lẫn VPS + Caddy. Cần HTTPS cho điện thoại + thông báo. |
| 2 | Đơn vị tạ | **Chỉ kg** ở v1. | Thêm lb sau chỉ cần đổi phần hiển thị. |
| 3 | Mục tiêu lồng nhau | **Có, dạng liên kết tuỳ chọn**: mục tiêu có thể "phục vụ" một mục tiêu của kỳ dài hơn (tuần → tháng → năm). Không tự cộng dồn tiến độ. | Thêm nút "Chuyển sang kỳ sau" cho mục tiêu chưa xong (mục tiêu đo bằng số chỉ chuyển phần còn thiếu). |
| 4 | Âm lịch | **Có.** Ngày quan trọng lặp hằng năm có thể chọn "theo âm lịch" (Tết, giỗ…). Lịch tuần/tháng hiển thị ngày âm. | Thuật toán Hồ Ngọc Đức (UTC+7), đã kiểm tra với Tết 2023–2027 và tháng nhuận 2025. Tháng thiếu (29 ngày) → ngày 30 lùi về 29. |
| 5 | Đồng bộ Google Calendar | **Một chiều qua link .ics** (Cài đặt → sao chép link, dán vào Google Calendar "Từ URL"). | Link có token bí mật sinh từ `SECRET_KEY`; đổi `SECRET_KEY` = thu hồi link. Đồng bộ hai chiều để sau nếu thật sự cần. |
| 6 | Theo dõi cơ thể | **Có, bản đơn giản:** cân nặng + vòng eo theo ngày, biểu đồ cân nặng, đưa vào dữ liệu cho AI phân tích. | Ảnh cơ thể: chưa làm. |
| 7 | Ngân sách LLM | **Chưa chốt — cần chủ dự án quyết.** | Đã giảm chi phí: AI chỉ chạy khi bấm nút, mọi câu trả lời được lưu để xem lại miễn phí, mặc định model rẻ `gemini-2.5-flash`. |

### Quyết định chi tiết khác (agent tự chốt khi code)

- Lặp lịch: giao diện chọn Không lặp / Hằng ngày / T2–T6 / Hằng tuần (chọn thứ) / Hằng tháng / Hằng năm, có "mỗi N" và "lặp đến ngày". Xoá được **chỉ một lần lặp** (lưu `skip_dates`).
- Khung giờ qua nửa đêm (vd 23:00–01:00) tự kết thúc vào hôm sau.
- Mục tiêu đo bằng số tự chuyển "xong" khi đạt chỉ tiêu.
- Ghi buổi tập: set được điền sẵn theo giáo án (rep tối thiểu + mức tạ), hiện "lần trước" của từng bài, có đồng hồ nghỉ giữa set (rung khi hết giờ), set đúng mục tiêu tô xanh.
- Sửa giáo án giữ nguyên id của buổi/bài đã có → lịch sử tập vẫn gắn đúng.
- Bài bodyweight (0 kg) không hiện trong biểu đồ 1RM.
- Trong buổi tập có nút **"Đổi bài"** (vd máy đang bận): các set chưa làm chuyển sang bài khác cùng nhóm cơ, vẫn tính đúng giáo án.
- Cảnh báo tuần: "thiếu buổi" chỉ hiện khi số ngày còn lại trong tuần không đủ để bù; "tập thiếu nhóm cơ" chỉ đánh giá khi tuần đã kết thúc; "tập quá nhiều" hiện ngay.
- Cài đặt có nút **tải bản sao lưu** (file SQLite nhất quán, tạo bằng backup API của SQLite).
- Server ghi cảnh báo khi `APP_PASSWORD` / `SECRET_KEY` còn giá trị mặc định.
- AI đề xuất giáo án chỉ được dùng bài trong thư viện; bài lạ bị bỏ qua và báo lại; bản nháp phải bấm "Lưu thành giáo án" mới tạo.
- Chống dò mật khẩu: sai 10 lần trong 15 phút → khoá IP đó 15 phút; mỗi lần sai chờ 1 giây.
- Lược đồ DB tạo bằng `create_all` (chưa dùng Alembic). Khi đổi cột của bảng đã có dữ liệu cần thêm migration.

## 6. Trạng thái & việc phiên sau

- **Trạng thái (2026-11-27, cuối phiên đêm):** v1 đã chạy được đầu-cuối.
  - Backend: đủ API cho đăng nhập, lịch (lặp/tick/xoá 1 lần), mục tiêu, ngày quan trọng (âm lịch), Hôm nay, gym (thư viện, giáo án, buổi tập, tuần, tăng tiến, 1RM), cân nặng, AI (phân tích / giáo án / gợi ý bài), cài đặt, Web Push, link .ics. 15 test tự động đều qua (`uv run pytest`).
  - Frontend: Hôm nay, Lịch (ngày/tuần/tháng/năm), Mục tiêu, Tập luyện (Buổi tập, Giáo án, Tiến độ, Thư viện, AI), Cài đặt; song ngữ; giao diện điện thoại (thanh điều hướng dưới) và máy tính (thanh bên); tự theo chế độ tối.
  - Đã chạy thử E2E bằng trình duyệt headless (đăng nhập → thêm lịch lặp → tick → mục tiêu → ngày giỗ âm lịch → tạo giáo án → tập + tick set → kết thúc → tiến độ → cân nặng), cả màn hình máy tính lẫn điện thoại, không lỗi console.
- **Chưa kiểm tra được:** thông báo đẩy trên thiết bị thật (cần HTTPS), gọi Gemini thật (chưa có API key trong `.env`).
- **Git:** đã khởi tạo ở `life-planner/` trên nhánh `main` (đã xoá `backend/.git` rỗng theo xác nhận của chủ dự án).
- **Việc phiên sau:**
  1. Chốt nơi deploy (câu 1) + ngân sách LLM (câu 7).
  2. Điền `GEMINI_API_KEY`, thử 3 tính năng AI với dữ liệu thật.
  3. Cài lên điện thoại, bật thông báo, kiểm tra nhắc việc.
  4. Thêm Alembic trước khi đổi lược đồ DB lần đầu.
