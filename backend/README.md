# Backend MeetHub

Tài liệu này mô tả phần backend: cấu trúc mã nguồn, luồng xử lý chính, cơ chế xác thực, phân quyền trong phòng họp, các vòng lặp nền và cách mở rộng. Tổng quan dự án, cách cài đặt và cấu hình chung nằm ở [README gốc](../README.md).

## Công nghệ

| Thành phần | Phiên bản | Vai trò |
| --- | --- | --- |
| FastAPI | 0.115.6 | Khung API và WebSocket |
| uvicorn[standard] | 0.32.1 | Máy chủ ASGI |
| SQLAlchemy | 2.0.36 | ORM, truy vấn |
| pyodbc | 5.2.0 | Kết nối SQL Server (production) |
| pydantic / pydantic-settings | 2.10.3 / 2.6.1 | Schema đầu vào và đọc cấu hình |
| PyJWT | 2.10.1 | Ký và kiểm tra token (HS256) |
| bcrypt | 4.2.1 | Băm mật khẩu |
| livekit-api | 0.8.2 | Tạo token, đổi quyền và đưa người ra khỏi phòng trên LiveKit |
| python-docx | 1.2.0 | Xuất biên bản ra `.docx` |
| tzdata | 2026.6 | Múi giờ `Asia/Ho_Chi_Minh` khi không có múi giờ hệ thống |

Kiểm thử dùng `pytest` 8.3.4 và `httpx` 0.28.1 (file `requirements-dev.txt`).

## Cấu trúc thư mục

```
backend/
├── run.py                       khởi động uvicorn (0.0.0.0:8000, không reload, một tiến trình)
├── create_admin.py              tạo tài khoản quản trị đầu tiên (hỏi trên terminal)
├── requirements.txt
├── requirements-dev.txt
├── Dockerfile
├── .env.example
├── recordings/                  thư mục video mặc định (RECORDINGS_PATH)
├── app/
│   ├── main.py                  tạo FastAPI, vòng đời ứng dụng, vòng lặp nền, gắn router
│   ├── config.py                Settings (đọc .env) và kiểm tra secret
│   ├── database.py              engine, SessionLocal, get_db, ensure_database
│   ├── models.py                các bảng ORM
│   ├── schemas.py               schema Pydantic cho request và response
│   ├── serializers.py           chuyển model thành schema đầu ra
│   ├── security.py              băm mật khẩu, tạo và giải mã JWT
│   ├── deps.py                  dependency xác thực: get_current_session, get_current_user, get_admin_user
│   ├── session_service.py       phiên thiết bị: mở, thu hồi, giới hạn số thiết bị
│   ├── ratelimit.py             bộ đếm đăng nhập sai (lưu trong cơ sở dữ liệu)
│   ├── settings_service.py      đọc và ghi bảng cấu hình hệ thống
│   ├── org.py                   cây đơn vị, tổ tiên/hậu duệ, danh sách người có quyền duyệt
│   ├── livekit_service.py       quyền LiveKit, token tham gia, cưỡng chế quyền, đưa người ra
│   ├── realtime.py              ConnectionHub: danh sách WebSocket theo người dùng
│   ├── recording_service.py     thư mục lưu video, xóa video quá hạn
│   ├── series_service.py        lịch định kỳ, sinh buổi họp, nhắc lịch
│   ├── minutes_export.py        dựng file .docx cho biên bản
│   └── routers/
│       ├── auth.py              đăng nhập, đăng ký, phiên, đổi mật khẩu, nhật ký đăng nhập
│       ├── friends.py           tìm người dùng, kết bạn, bạn bè
│       ├── org.py               cây cơ quan và danh sách thành viên
│       ├── meetings.py          tạo, vào, rời, kết thúc, điều khiển phòng, chat, đưa người ra
│       ├── access.py            yêu cầu vào phòng: xem, duyệt, từ chối
│       ├── notes.py             ghi chú cá nhân, biên bản, xuất biên bản
│       ├── series.py            lịch định kỳ
│       ├── calls.py             gọi trực tiếp 1-1 và từ chối cuộc gọi
│       ├── recordings.py        ghi hình cuộc họp, quay màn hình cá nhân, video đã lưu
│       ├── admin.py             quản trị: tài khoản, phê duyệt, cấu hình, tổ chức, nhật ký, xóa video
│       └── ws.py                WebSocket /ws
├── scripts/
│   ├── backup.py                sao lưu cơ sở dữ liệu và thư mục video
│   └── restore.py               khôi phục từ một thư mục sao lưu
└── tests/                       bộ test (xem mục Kiểm thử)
```

## Khởi động và vòng đời ứng dụng

`app/main.py` tạo `FastAPI` với hàm `lifespan`. Khi khởi động, `lifespan` thực hiện theo thứ tự:

1. Gọi `enforce_secrets(settings)`. Ở chế độ `APP_ENV=production`, hàm này ném lỗi nếu còn secret mặc định, và tiến trình dừng. Ở chế độ khác, các vấn đề chỉ được ghi log với tiền tố "Cảnh báo bảo mật".
2. Gọi `ensure_database()` rồi `Base.metadata.create_all()`. Nếu kết nối database lỗi, thử lại tối đa 30 lần, mỗi lần cách 2 giây, rồi báo lỗi.
3. Khởi động hai task nền (`asyncio.create_task`).
4. `yield`, cho ứng dụng chạy. Khi tắt, hai task bị hủy và `engine.dispose()` được gọi.

Các router được gắn theo thứ tự: auth, org, friends, meetings, notes, series, access, calls, recordings, admin, ws. Endpoint `GET /api/health` trả `{"status": "ok"}` để kiểm tra nhanh.

### Vòng lặp nền

| Hàm | Chu kỳ | Việc làm |
| --- | --- | --- |
| `_purge_loop` | 3600 giây | Gọi `run_purge_once()` trong thread riêng, xóa video đã quá `recording_retention_days` |
| `_schedule_loop` | 30 giây (nhắc lịch), 3600 giây (sinh lịch) | `run_reminders_once()` gửi `meeting_reminder`. `run_generation_once()` gọi `ensure_all_series()` để sinh các buổi định kỳ |

Các vòng lặp dùng `asyncio.to_thread` để không chặn event loop, vì các hàm này thao tác database đồng bộ.

## Cơ sở dữ liệu

### Kết nối

`app/database.py` chọn engine theo `DATABASE_URL`:

- Nếu là `mssql+pyodbc`, engine có pool (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`), `pool_pre_ping` và `fast_executemany`.
- Nếu là SQLite, engine dùng `pool_pre_ping`. Cách này dùng cho test và chạy thử.

`ensure_database()` chỉ làm việc khi dùng SQL Server: kết nối tới `master` và tạo database với collation `Latin1_General_100_CI_AI` nếu chưa có.

`get_db()` là dependency cấp một `Session` cho mỗi request. `SessionLocal` có `expire_on_commit=False`, nên đối tượng vẫn đọc được sau khi commit.

### Các bảng chính

| Bảng (model) | Nội dung |
| --- | --- |
| `org_units` | Cây đơn vị, có `parent_id` |
| `users` | Tài khoản, quyền quản trị, trưởng đơn vị, trạng thái duyệt |
| `system_settings` | Cặp khóa và giá trị cấu hình |
| `login_logs` | Mỗi lần đăng nhập: thành công hay không, lý do, IP, trình duyệt |
| `login_failures` | Bộ đếm đăng nhập sai theo khóa (`key`), có thời điểm |
| `user_sessions` | Phiên thiết bị: thời điểm đăng nhập, lần cuối hoạt động, IP, trình duyệt, lý do thu hồi |
| `friendships` | Quan hệ bạn bè và trạng thái lời mời |
| `meetings` | Cuộc họp: mã, tiêu đề, người tổ chức, thời gian, trạng thái, khóa micro/camera/chia sẻ/chat, liên kết lịch định kỳ, thời điểm đã nhắc |
| `meeting_invites` | Người được mời |
| `meeting_participants` | Người đang hoặc đã tham gia, kèm `blocked_sources` (quyền bị khóa riêng) |
| `join_requests` | Yêu cầu vào phòng và kết quả |
| `recordings` | Bản ghi: người quay, tên file, trạng thái (`recording`, `completed`, `interrupted`) |
| `chat_messages` | Lịch sử chat |
| `meeting_notes` | Ghi chú cá nhân, gắn với tác giả |
| `meeting_minutes`, `minute_actions` | Biên bản và các việc cần làm |
| `meeting_series`, `meeting_series_invites` | Lịch định kỳ và danh sách người được mời vào lịch |

`Meeting` có quan hệ với `host`, `invites`, và các bảng liên quan. Bảng `login_failures` được thêm sau cùng và đã có DDL trong `database.sql`.

### Nâng cấp schema

Không có migration tự động (Alembic). `create_all()` chỉ tạo bảng còn thiếu, không thêm cột vào bảng đã có. Khi thêm cột, cần cập nhật `database.sql` và chạy script trên SQL Server. Xem mục "Nâng cấp phiên bản" trong README gốc.

## Xác thực và phiên

### Token

`security.create_access_token(user_id, session_id)` tạo JWT HS256 với claim `sub` (id người dùng) và `sid` (id phiên). Thời hạn lấy từ `JWT_EXPIRE_MINUTES`. `decode_token` trả về cặp `(user_id, session_id)`.

### Kiểm tra mỗi request

`deps.get_current_session` làm các bước sau:

1. Đọc header `Authorization: Bearer`. Thiếu header hoặc token không hợp lệ thì trả 401.
2. Tìm `UserSession` theo `sid`, kiểm tra `user_id` khớp.
3. Nếu phiên đã bị thu hồi, trả 401 với thông báo theo lý do thu hồi (`REVOKE_MESSAGES`). Ví dụ: đăng nhập ở thiết bị khác, đổi mật khẩu, quản trị viên thu hồi.
4. Gọi `touch()`: cập nhật `last_seen_at` nếu đã quá 5 phút kể từ lần cập nhật trước, để không ghi database ở mỗi request.

`deps.get_current_user` thêm một bước: người dùng phải tồn tại, đang hoạt động và có `approval_status == "approved"`. `get_admin_user` thêm kiểm tra `is_admin`, trả 403 nếu không đủ quyền.

### Phiên thiết bị

`session_service.open_session` tạo phiên mới khi đăng nhập. Nếu `max_devices > 0` và số phiên đang hoạt động đã đạt giới hạn, các phiên cũ nhất bị thu hồi với lý do `new_login` cho đến khi còn chỗ. `describe_device` tạo tên thiết bị dễ đọc từ chuỗi User-Agent, dùng cho danh sách phiên.

`is_alive(session)` kiểm tra phiên chưa bị thu hồi và chưa hết thời hạn `_lifetime_start()`. `session_is_active(db, user_id, session_id)` dùng cho WebSocket.

Các điểm thu hồi phiên:

- Đăng nhập mới vượt giới hạn: `new_login`.
- `POST /api/auth/change-password`: thu hồi các phiên khác với lý do `password`.
- `DELETE /api/auth/sessions/{id}` và `POST /api/auth/logout`: lý do `user`.
- `POST /api/admin/users/{id}/revoke-sessions`: thu hồi toàn bộ phiên của một người dùng.

### Chống dò mật khẩu

`ratelimit.py` lưu mọi lần sai trong bảng `login_failures`, nên các tiến trình dùng chung bộ đếm và bộ đếm còn sau khi khởi động lại.

- `retry_after(db, key, max_failures, window_seconds)`: trả số giây còn phải chờ nếu số lần sai trong cửa sổ đã đạt ngưỡng, hoặc `None`.
- `record_failure(db, key)`: ghi một lần sai, đồng thời xóa bản ghi cũ hơn một ngày.
- `reset(db, key)`: xóa bộ đếm khi đăng nhập thành công.
- `clear_all(db)`: dùng trong test.

`routers/auth.py` dùng khóa theo tên đăng nhập. Ngưỡng và thời gian khóa lấy từ `login_max_failures` và `login_lock_minutes`.

## Phân quyền phòng họp

### Ai được vào phòng

`routers/meetings.py` có hai hàm trung tâm:

- `get_meeting_or_404(db, code)`: tìm cuộc họp theo mã.
- `can_access(db, meeting, user)`: đúng nếu người dùng là người tổ chức, có lời mời, hoặc có yêu cầu vào phòng đã được duyệt (`join_requests.status == "approved"`).

`POST /api/meetings/{code}/join` kiểm tra thêm:

- Cuộc họp đã kết thúc: trả 410.
- Người dùng đã ở một phòng khác: trả 409. Tham số `force=true` cho phép đưa thiết bị đang ở phòng kia ra.
- Người không có quyền: trả 403, và phải gửi `POST /{code}/request-access`.

Khi được vào, `build_join_token` tạo token LiveKit với quyền theo `allowed_sources`:

- Người tổ chức được `room_admin` và mọi nguồn.
- Người khác nhận danh sách nguồn còn được phép, dựa trên khóa của cả phòng (`lock_mic`, `lock_camera`, `lock_screen`) và khóa riêng từ `blocked_sources`.

### Duyệt yêu cầu vào phòng

`approver_ids(db, host)` trong `org.py` trả về tập id có quyền duyệt: người tổ chức, cùng những người có `is_unit_head = True` và đã được duyệt, thuộc đơn vị của người tổ chức hoặc một trong các đơn vị cha của đơn vị đó. `routers/access.py` dùng tập này để quyết định ai thấy và ai được duyệt yêu cầu.

### Cấu trúc quyền LiveKit

`livekit_service.py` định nghĩa ba loại điều khiển: `mic`, `camera`, `screen`. Mỗi loại ánh xạ sang nguồn track của LiveKit:

| Loại | Nguồn LiveKit |
| --- | --- |
| `mic` | `microphone` |
| `camera` | `camera` |
| `screen` | `screen_share`, `screen_share_audio` |

Lưu ý quan trọng: trong LiveKit, danh sách `can_publish_sources` rỗng nghĩa là cho phép tất cả. Vì vậy `build_join_token` đặt `can_publish = False` khi danh sách rỗng, không truyền danh sách rỗng trực tiếp.

`enforce_user(room, user_id, sources, mute_kinds)` áp dụng quyền cho người đang trong phòng mà không cần họ tham gia lại:

1. Cập nhật `ParticipantPermission` qua LiveKit API.
2. Tắt track đang phát của nguồn không còn được phép, hoặc thuộc `mute_kinds`.

Các hàm khác: `disconnect_user` đưa mọi kết nối của một người ra khỏi phòng (dựa trên tiền tố identity `{user_id}-`), `user_is_connected` kiểm tra có đang kết nối không, `delete_room` xóa phòng khi kết thúc.

### Điều khiển trong phòng

Các endpoint điều khiển nằm trong `routers/meetings.py`, chỉ người tổ chức được gọi:

- `POST /{code}/controls`: đặt `lock_mic`, `lock_camera`, `lock_screen`, `lock_chat`. Áp dụng cho cả phòng, rồi gửi trạng thái qua data channel.
- `POST /{code}/participants/{identity}/control`: khóa hoặc mở khóa một loại điều khiển cho một người, lưu vào `blocked_sources` để giữ lại khi người đó vào lại. Không áp dụng cho chính người tổ chức.
- `POST /{code}/participants/{identity}/remove`: đưa người ra khỏi phòng. Không cho phép đưa chính mình hoặc người tổ chức ra.
- `POST /{code}/end`: đánh dấu kết thúc, xóa phòng trên LiveKit, đánh dấu các bản ghi đang chạy là `interrupted`.

`POST /{code}/messages` trả 403 khi `lock_chat` đang bật.

## WebSocket và thông báo thời gian thực

### Giao thức

`routers/ws.py` thực hiện xác thực hai bước:

1. `accept()` kết nối.
2. Chờ tối đa `AUTH_TIMEOUT_SECONDS` (10 giây) một tin nhắn văn bản JSON `{"type": "auth", "token": "..."}`.
3. Giải mã token và kiểm tra `session_is_active`. Nếu không đạt, đóng kết nối với mã `UNAUTHORIZED = 4401`.
4. Gửi `{"type": "ready"}`, đăng ký kết nối vào `hub`, rồi đọc tin nhắn cho đến khi ngắt. Tin nhắn từ client (như `ping`) bị bỏ qua.

Token không nhận qua URL, nên không xuất hiện trong log truy cập của proxy.

### ConnectionHub

`realtime.py` có một instance `hub` toàn cục, giữ `dict[user_id → set[WebSocket]]` trong bộ nhớ:

- `connect(user_id, ws)` và `disconnect(user_id, ws)` thêm và xóa kết nối, dùng một `asyncio.Lock`.
- `send_to_user(user_id, message)` gửi JSON tới mọi kết nối của người dùng. Kết nối lỗi bị gỡ khỏi danh sách.

Hạn chế quan trọng: danh sách này chỉ có trong một tiến trình. Nếu chạy nhiều worker, thông báo chỉ tới được kết nối nằm trong cùng tiến trình với nơi phát sinh sự kiện. Muốn mở rộng, cần thay hub bằng Redis pub/sub.

### Các loại thông báo

Gửi từ các router qua `hub.send_to_user` hoặc từ vòng lặp nhắc lịch:

| `type` | Nơi phát sinh |
| --- | --- |
| `friend_request`, `friend_accepted` | `routers/friends.py` |
| `meeting_invite` | `routers/meetings.py`, `routers/series.py` |
| `meeting_reminder` | `series_service.due_reminders` (gửi tới người tổ chức và người được mời) |
| `join_request`, `join_request_decided` | `routers/meetings.py`, `routers/access.py` |
| `call_invite`, `call_declined` | `routers/calls.py` |
| `registration_pending` | `routers/auth.py` (gửi tới quản trị viên) |

## Lịch định kỳ và nhắc lịch

`series_service.py` dùng múi giờ `Asia/Ho_Chi_Minh` (`APP_TZ`) để tính giờ họp. Các giá trị lưu trong database là UTC.

- `series_occurrences(series, now)`: tính các thời điểm bắt đầu trong khoảng `HORIZON_DAYS = 56` ngày (8 tuần) tới, theo các thứ trong tuần và giờ bắt đầu của lịch.
- `ensure_series_meetings(db, series, now)`: tạo các `Meeting` còn thiếu cho lịch, gắn `series_id`, mời người trong lịch. Buổi đã có thì bỏ qua, nên chạy lại nhiều lần vẫn an toàn.
- `cancel_series(db, series, now)`: đánh dấu lịch không còn hoạt động, rồi xóa các buổi chưa bắt đầu trong tương lai cùng lời mời và yêu cầu vào phòng của chúng.
- `due_reminders(db, now)`: tìm cuộc họp chưa bắt đầu, chưa nhắc, không phải phòng riêng, sắp tới trong `reminder_minutes`. Mỗi cuộc họp được "nhận" bằng một lệnh `UPDATE ... WHERE reminded_at IS NULL` và kiểm tra `rowcount == 1`. Nhờ vậy, ngay cả khi nhiều tiến trình cùng chạy, một cuộc họp chỉ được nhắc một lần.

`routers/series.py` cung cấp `POST` (tạo lịch), `GET` (danh sách) và `DELETE /{id}` (hủy, chỉ người tổ chức). Ngày kết thúc của lịch là tùy chọn.

## Ghi hình và video

`recording_service.py` lưu file tại `RECORDINGS_PATH`, đặt tên theo bản ghi.

- Ghi hình cuộc họp: `POST /api/meetings/{code}/recordings` tạo bản ghi cho người bấm ghi.
- Quay màn hình cá nhân: `POST /api/screen-recordings`, không gắn với cuộc họp.
- Nhận dữ liệu: `POST /api/recordings/{id}/chunks` nhận luồng nhị phân và ghi nối tiếp vào file. Trình duyệt gửi đoạn 5 giây.
- Dừng: `POST /api/recordings/{id}/stop` đánh dấu `completed`.
- Danh sách: `GET /api/recordings` chỉ trả bản ghi do chính người dùng bắt đầu (`started_by`), tối đa 300 bản ghi.
- Tải và xóa: `GET /api/recordings/{id}/file` và `DELETE /api/recordings/{id}`, cùng điều kiện chủ sở hữu.

`purge_expired_recordings(db)` xóa file và bản ghi quá `recording_retention_days`. Nếu giá trị là 0, không xóa gì. `run_purge_once()` được gọi bởi vòng lặp nền và endpoint `POST /api/admin/recordings/purge`.

Tắt ghi hình toàn hệ thống: đặt `recording_enabled = false`. Các endpoint bắt đầu ghi sẽ từ chối.

## Ghi chú và biên bản

`routers/notes.py` có ba nhóm endpoint:

- Ghi chú: mỗi người chỉ đọc, tạo và xóa ghi chú của chính mình (`author_id == me.id`). Người khác không thấy.
- Biên bản: `GET` và `PUT /{code}/minutes` yêu cầu `can_access`. Người dự họp xem được, nhưng chỉ người tổ chức được sửa (kiểm tra trong `save_minutes`).
- Xuất: `GET /{code}/minutes/export` gọi `minutes_export.build_minutes_docx`, trả về file `.docx` với múi giờ `Asia/Ho_Chi_Minh`.

## Cấu hình

`config.py` định nghĩa lớp `Settings` (pydantic-settings), đọc `backend/.env` và biến môi trường. Biến môi trường ghi đè file.

Danh sách đầy đủ và ý nghĩa nằm ở [README gốc](../README.md#cấu-hình). Các hằng số không cấu hình được:

| Hằng số | Vị trí | Giá trị |
| --- | --- | --- |
| `INSECURE_VALUES` | `config.py` | `change-me`, `devsecret`, `devkey`, `test-secret-key` |
| `PLACEHOLDER_PREFIX` | `config.py` | `replace-with` |
| `MIN_SECRET_LENGTH` | `config.py` | 32 ký tự |
| `AUTH_TIMEOUT_SECONDS` | `routers/ws.py` | 10 giây |
| `TOUCH_INTERVAL` | `session_service.py` | 5 phút |
| `RETENTION` (bộ đếm đăng nhập) | `ratelimit.py` | 1 ngày |
| `HORIZON_DAYS` | `series_service.py` | 56 ngày |
| `PURGE_INTERVAL_SECONDS` | `main.py` | 3600 giây |
| `REMINDER_INTERVAL_SECONDS` | `main.py` | 30 giây |
| `GENERATION_INTERVAL_SECONDS` | `main.py` | 3600 giây |

Kiểm tra secret: `secret_problems(cfg)` trả danh sách vấn đề của `JWT_SECRET`, `LIVEKIT_API_KEY` và `LIVEKIT_API_SECRET`. `enforce_secrets(cfg)` ném `RuntimeError` khi `APP_ENV=production` và có vấn đề, ngược lại trả danh sách để ghi cảnh báo.

## Scripts

Chạy từ thư mục `backend`:

```bash
python scripts\backup.py --dest D:\MeetHubBackup
python scripts\backup.py --dest D:\MeetHubBackup --skip-recordings
python scripts\restore.py --from D:\MeetHubBackup\backup-<thời gian> --yes
python scripts\restore.py --from D:\MeetHubBackup\backup-<thời gian> --recordings-to D:\recordings --yes
```

- `backup.py` với SQLite dùng API backup của `sqlite3`. Với SQL Server, lệnh `BACKUP DATABASE` được gửi qua `master` với autocommit.
- Cả hai chế độ đều sao lưu thư mục video trừ khi có `--skip-recordings`.
- `restore.py` ghi đè database và thư mục video hiện tại. Không có `--yes`, script hỏi xác nhận trước khi ghi đè.

Chi tiết và cách đặt lịch tự động: [BACKUP.md](../BACKUP.md).

## Kiểm thử

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests -q
```

`tests/conftest.py` đặt `DATABASE_URL` trỏ tới file SQLite `tests/test_meeting.db`, xóa và tạo lại schema trước mỗi test (`fixture fresh_database`), xóa bộ đếm đăng nhập bằng `clear_all`, và đặt thư mục video tạm cho từng test. Chạy test không cần SQL Server.

| File | Số test | Phạm vi |
| --- | --- | --- |
| `test_api.py` | 19 | Đăng ký, phê duyệt, cấu hình, cây tổ chức, bạn bè, kết nối API |
| `test_backup.py` | 14 | Sao lưu và khôi phục |
| `test_features.py` | 29 | Cuộc họp, vào phòng, duyệt yêu cầu, ghi hình, chat, nhật ký |
| `test_host_controls.py` | 7 | Khóa phòng, khóa riêng, đưa người ra |
| `test_livekit_permissions.py` | 4 | Quyền token và cưỡng chế quyền |
| `test_notes_series.py` | 9 | Ghi chú, biên bản, lịch định kỳ, nhắc lịch |
| `test_realtime_auth.py` | 4 | Xác thực WebSocket: đúng, sai, thiếu auth, token trên URL |
| `test_security_config.py` | 8 | Kiểm tra secret, bộ đếm đăng nhập trong database |
| `test_sessions.py` | 13 | Phiên thiết bị, giới hạn số máy, thu hồi, đổi mật khẩu |

Tổng: 107 test. Trước khi commit thay đổi backend, nên chạy thêm `pyflakes app tests`. Hiện còn một cảnh báo về import không dùng trong `app/routers/admin.py` (hàm `build_tree`).

## Thêm một endpoint

1. Thêm schema vào `schemas.py` nếu cần request và response mới.
2. Viết hàm trong router phù hợp, hoặc tạo router mới trong `routers/` và gắn trong `main.py` bằng `app.include_router`.
3. Dùng `Depends(get_current_user)` hoặc `Depends(get_admin_user)` cho endpoint cần đăng nhập. Kiểm tra quyền trong hàm, không chỉ dựa vào giao diện.
4. Nếu endpoint đổi trạng thái phòng (khóa, đưa người ra), gọi `enforce_user` hoặc `disconnect_user` để quyền LiveKit khớp với dữ liệu.
5. Nếu cần báo cho người dùng, dùng `hub.send_to_user` qua `BackgroundTasks` như `routers/access.py`.
6. Nếu thêm bảng hoặc cột, cập nhật `models.py`, `database.sql`, và thêm test.
7. Viết test trong `tests/`, chạy lại toàn bộ bộ test.

## Giới hạn đã biết

- Hub realtime nằm trong bộ nhớ của một tiến trình. Chỉ chạy một worker.
- Sinh lịch định kỳ chưa có khóa phân tán. Chạy nhiều tiến trình có thể tạo buổi trùng, nên cũng cần một tiến trình.
- Không có migration tự động; schema nâng cấp bằng `database.sql`.
- Chưa có refresh token.
- Lịch định kỳ chưa sửa được chuỗi đã tạo và chưa xuất `.ics`.
- Test chạy trên SQLite. Nhánh SQL Server của `ensure_database`, `backup_mssql` và `restore_mssql` chưa có test tự động.
