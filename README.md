# MeetHub: nền tảng họp trực tuyến nội bộ

MeetHub là hệ thống họp video dùng trong nội bộ cơ quan. Dữ liệu và video nằm trên máy chủ của cơ quan, không phụ thuộc dịch vụ bên ngoài, và có thể chạy trong mạng LAN không có internet.

Công nghệ chính:

- Backend: FastAPI, SQLAlchemy 2.0, SQL Server (production) hoặc SQLite (chạy thử và test).
- Frontend: React 18, Vite, react-router, livekit-client.
- Media: LiveKit server (SFU). Ghi hình chạy trên trình duyệt của người ghi nên không cần egress, Redis hay object storage.
- Cơ sở dữ liệu nâng cấp thủ công bằng `database.sql`.

## Mục lục

1. [Tính năng](#tính-năng)
2. [Kiến trúc](#kiến-trúc)
3. [Chạy thử trên máy phát triển](#chạy-thử-trên-máy-phát-triển)
4. [Triển khai production](#triển-khai-production)
5. [Cấu hình](#cấu-hình)
6. [Tích hợp và giao thức](#tích-hợp-và-giao-thức)
7. [Bảo mật](#bảo-mật)
8. [Vận hành](#vận-hành)
9. [Kiểm thử](#kiểm-thử)
10. [Cấu trúc thư mục](#cấu-trúc-thư-mục)
11. [Giới hạn hiện tại và hướng phát triển](#giới-hạn-hiện-tại-và-hướng-phát-triển)
12. [Tài liệu chi tiết từng phần](#tài-liệu-chi-tiết-từng-phần)

## Tính năng

### Tài khoản và phiên đăng nhập

- Đăng nhập bằng JWT, mật khẩu băm bcrypt, đổi mật khẩu.
- Mỗi lần đăng nhập mở một phiên thiết bị. Số thiết bị tối đa mỗi tài khoản đặt trong cấu hình (`max_devices`, mặc định 2, 0 là không giới hạn). Khi vượt quá, phiên cũ nhất bị đăng xuất.
- Người dùng xem và thu hồi các phiên đang đăng nhập ở mục Tài khoản. Quản trị viên thu hồi toàn bộ phiên của một người dùng.
- Đăng nhập sai nhiều lần sẽ bị khóa tạm thời. Số lần sai và thời gian khóa chỉnh được trong cấu hình. Bộ đếm lưu trong cơ sở dữ liệu nên còn hiệu lực sau khi khởi động lại máy chủ.
- Mọi lần đăng nhập đều được ghi nhật ký, kèm địa chỉ IP và trình duyệt.
- Đăng ký yêu cầu họ tên, tên đăng nhập, số điện thoại và đơn vị. Mặc định tài khoản mới chờ quản trị viên phê duyệt. Có thể tắt tự đăng ký hoặc bước phê duyệt.

### Cơ cấu tổ chức và kết bạn

- Cây cơ quan và phòng ban. Mỗi người thuộc một đơn vị và có thể là trưởng phòng.
- Quản trị viên thêm, đổi tên, chuyển và xóa đơn vị. Không xóa được đơn vị còn đơn vị con hoặc còn thành viên.
- Chọn đơn vị trên cây để xem thành viên. Có thể gửi lời mời kết bạn cho nhiều người cùng lúc.
- Gọi trực tiếp 1-1 cho bạn bè, có thông báo cuộc gọi đến theo thời gian thực.

### Họp

- Mỗi cuộc họp có mã phòng gồm 9 chữ số.
- Người được mời vào thẳng phòng. Người khác nhập mã phòng sẽ gửi yêu cầu vào phòng. Người tổ chức hoặc trưởng phòng của đơn vị người tổ chức (và các đơn vị cấp trên) duyệt yêu cầu, có thể duyệt ngay trên giao diện.
- Một tài khoản chỉ tham gia một cuộc họp tại một thời điểm. Vào phòng khác khi đang ở phòng khác sẽ báo xung đột, người dùng có thể chọn đưa thiết bị kia ra.
- Trong phòng: video, âm thanh, chia sẻ màn hình, chat có lưu lịch sử, danh sách người tham gia, kết thúc cuộc họp.
- Giơ tay: người tham gia bấm "Giơ tay", viền video của họ sáng lên. Rê chuột vào nút đếm số người giơ tay để xem danh sách tên. Người tổ chức có thể hạ tay của người khác.
- Phản ứng nhanh: 👍 👏 ❤️ 😂 🎉 hiện nổi trên màn hình trong 3 giây.

### Điều khiển người tham gia (người tổ chức)

- Khóa micro, camera, chia sẻ màn hình hoặc chat cho cả phòng. Quyền được áp dụng ở máy chủ, người bị khóa không bật lại được bằng cách bấm nút.
- Tắt tiếng, khóa hoặc mở khóa micro và camera của từng người. Khóa chia sẻ màn hình riêng cho từng người.
- Đưa người ra khỏi phòng. Việc khóa riêng được giữ lại kể cả khi người đó vào lại.
- Người tổ chức không bị tác động bởi các khóa này.

### Lịch họp, lịch định kỳ và nhắc lịch

- Đặt lịch một lần với thời gian bắt đầu. Danh sách cuộc họp hiển thị các buổi sắp tới.
- Lịch định kỳ: chọn các thứ trong tuần, giờ bắt đầu, từ ngày và đến ngày (tùy chọn). Hệ thống tự tạo các buổi họp trong 8 tuần tới. Hủy lịch định kỳ sẽ xóa các buổi chưa diễn ra.
- Người tổ chức và người được mời nhận thông báo nhắc lịch trước giờ họp. Số phút nhắc đặt trong cấu hình hệ thống (mặc định 10, 0 là tắt).

### Ghi chú và biên bản

- Ghi chú cá nhân ngay trong phòng họp. Mỗi người chỉ xem được ghi chú của chính mình.
- Biên bản cuộc họp: người tổ chức soạn tóm tắt, nội dung thảo luận, kết luận và danh sách công việc (người phụ trách, hạn, trạng thái). Người được mời xem được biên bản.
- Xuất biên bản ra file Word (`.docx`).

### Ghi hình và video đã lưu

- Mọi thành viên trong cuộc họp bấm "Ghi cuộc họp" để lưu bản ghi của riêng mình. Trình duyệt gửi từng đoạn 5 giây lên máy chủ và ghép thành một file webm.
- Mục "Video đã lưu" chỉ liệt kê video của chính người dùng. Chỉ người quay xem, tải và xóa được.
- Quay màn hình cá nhân (không thuộc cuộc họp) cũng có trong mục này, với cùng quyền truy cập.
- Quản trị viên đặt số ngày tự xóa video. Hệ thống kiểm tra mỗi giờ, hoặc quản trị viên bấm "Xóa ngay video quá hạn".
- Ghi hình dừng khi người ghi rời phòng, kết thúc cuộc họp hoặc đóng trang. Bản ghi đang chạy khi cuộc họp kết thúc được đánh dấu "Bị gián đoạn".

### Quản trị

- **Cấu hình hệ thống**: tên cơ quan, tự đăng ký, phê duyệt đăng ký, khóa đăng nhập tạm thời, số thiết bị tối đa, bật/tắt ghi hình, số ngày tự xóa video, số phút nhắc lịch.
- **Tài khoản**: tạo, tìm kiếm, sửa thông tin và đơn vị, khóa/mở khóa, cấp quyền quản trị, đặt lại mật khẩu, thu hồi phiên đăng nhập.
- **Phê duyệt đăng ký** và **cơ cấu tổ chức**.
- **Nhật ký đăng nhập** (lọc theo tên đăng nhập) và **nhật ký cuộc gọi** (lọc theo từ khóa và khoảng ngày).

## Kiến trúc

```
Trình duyệt ──HTTP /api──► FastAPI (backend) ──► SQL Server / SQLite
     │                        │   ▲
     │                        │   └─ vòng lặp nền: nhắc lịch, sinh buổi định kỳ, dọn video
     │                        └─► LiveKit API (tạo token, đổi quyền, đưa người ra)
     │
     ├──WebSocket /ws──► FastAPI (thông báo theo thời gian thực: lời mời, yêu cầu vào phòng, cuộc gọi, nhắc lịch)
     │
     └──WebRTC──► LiveKit server (video, âm thanh, chia sẻ màn hình, data channel cho chat/giơ tay/điều khiển)
```

Nguyên tắc thiết kế:

- Media đi qua LiveKit (SFU). Mỗi người chỉ gửi một luồng lên, máy chủ chuyển tiếp cho những người khác. Cách này tránh bùng nổ băng thông của mô hình mesh P2P.
- Quyền điều khiển phòng được áp dụng ở máy chủ thông qua quyền của LiveKit (`can_publish`, `can_publish_sources`). Giao diện chỉ phản ánh trạng thái đó.
- Trạng thái lâu dài (tài khoản, cuộc họp, lời mời, ghi chú, biên bản, bộ đếm đăng nhập sai, lịch sử nhắc) nằm trong cơ sở dữ liệu.
- Trạng thái tạm thời (giơ tay, phản ứng, danh sách đang kết nối WebSocket) không lưu xuống đĩa. Khi một người vào phòng muộn, họ hỏi các thành viên khác để đồng bộ.

Chi tiết từng tầng nằm trong [backend/README.md](backend/README.md) và [frontend/README.md](frontend/README.md).

## Chạy thử trên máy phát triển

### Yêu cầu

- Python 3.12 trở lên (đã kiểm tra với Python 3.13).
- Node.js 20 trở lên.
- SQL Server (Express hoặc Developer) đang chạy, hoặc bỏ qua và dùng SQLite cho chạy thử (xem `DATABASE_URL` ở phần cấu hình).
- ODBC Driver 18 for SQL Server, chỉ cần khi dùng SQL Server.
- LiveKit server. Tải `livekit-server` từ <https://github.com/livekit/livekit/releases>, hoặc `livekit-server.exe` trên Windows.

### Bước 1: Tạo hoặc nâng cấp cơ sở dữ liệu

Backend tự tạo database và các bảng khi khởi động. Nếu database đã có từ phiên bản trước, chạy toàn bộ `database.sql` trong SSMS hoặc Azure Data Studio. Script chỉ thêm những gì còn thiếu, chạy lại nhiều lần vẫn an toàn.

### Bước 2: Cấu hình và chạy backend

```bash
cd backend
copy .env.example .env
pip install -r requirements.txt
python run.py
```

Sửa `backend/.env`:

- SQL Server, đăng nhập SQL: `DATABASE_URL=mssql+pyodbc://sa:MATKHAU@localhost:1433/MeetingDB?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes`
- SQL Server, đăng nhập Windows: `DATABASE_URL=mssql+pyodbc://@localhost/MeetingDB?driver=ODBC+Driver+18+for+SQL+Server&trusted_connection=yes&TrustServerCertificate=yes`
- Instance có tên (ví dụ `SQLEXPRESS`): thay `localhost` bằng `localhost\SQLEXPRESS`.

Backend chạy tại <http://localhost:8000>, tài liệu API tại <http://localhost:8000/docs>.

### Bước 3: Tạo quản trị viên đầu tiên

```bash
cd backend
python create_admin.py
```

Script hỏi tên đăng nhập, tên hiển thị và mật khẩu (tối thiểu 8 ký tự). Đăng nhập bằng tài khoản này rồi vào mục **Quản trị** để cấu hình hệ thống và tạo cơ cấu tổ chức. Tài khoản tạo bằng script chưa có số điện thoại và đơn vị, nên bổ sung trong mục Tài khoản.

### Bước 4: Chạy LiveKit

Mở một terminal khác, đứng ở thư mục gốc:

```bash
livekit-server --config livekit/livekit-local.yaml --node-ip 127.0.0.1
```

File `livekit-local.yaml` khai báo key `devkey` với secret `devsecret`, khớp với giá trị mặc định của backend ở chế độ phát triển. Server chạy ở cổng 7880.

### Bước 5: Chạy frontend

```bash
cd frontend
npm install
npm run dev
```

Mở <http://localhost:5173>. Vite chuyển tiếp `/api` và `/ws` sang backend ở cổng 8000.

Khi backend khởi động ở chế độ `APP_ENV=development` mà còn secret mặc định, log sẽ có dòng "Cảnh báo bảo mật". Đây là cảnh báo, không chặn khởi động.

## Triển khai production

### Danh sách kiểm tra trước khi mở cho người dùng

1. **Đặt `APP_ENV=production`.** Ở chế độ này, backend từ chối khởi động nếu còn secret mặc định hoặc chuỗi mẫu từ `.env.example`.
2. **Tạo secret mới** cho `JWT_SECRET`, `LIVEKIT_API_SECRET` và `MSSQL_SA_PASSWORD`. Mỗi secret dài ít nhất 32 ký tự. Gợi ý tạo bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
3. **Đổi key LiveKit** (`LIVEKIT_API_KEY`) và cập nhật `livekit/livekit.yaml` cho khớp. Cặp key trong file này và trong `.env` phải giống nhau.
4. **Bật HTTPS.** Trình duyệt chỉ cho phép camera, micro và chia sẻ màn hình trên `https://` hoặc `http://localhost`. Nếu người dùng mở hệ thống bằng địa chỉ IP trong mạng LAN qua `http://`, họ sẽ không dùng được video và chia sẻ màn hình. Xem [OFFLINE.md](OFFLINE.md) về chứng chỉ TLS nội bộ.
5. **Chạy một tiến trình backend** (xem phần giới hạn bên dưới).
6. **Sao lưu tự động** bằng `backend/scripts/backup.py`, xem [BACKUP.md](BACKUP.md).
7. Chạy thử một buổi họp đầy đủ với nhiều người trên phần cứng thật.

### Chạy bằng Docker Compose

Mặc định, Compose chạy backend, frontend và LiveKit. SQL Server dùng là SQL Server đang có trên máy (hoặc máy khác trong mạng), khai báo qua `DATABASE_URL`. Hướng dẫn đầy đủ để đóng gói và triển khai trên máy khác nằm trong [note.md](note.md).

Tạo file `.env` ở thư mục gốc (cạnh `docker-compose.yml`) từ mẫu `.env.example` và điền các giá trị:

```bash
copy .env.example .env
docker compose up --build -d
```

`docker-compose.yml` bắt buộc các biến `DATABASE_URL`, `JWT_SECRET`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`. Thiếu biến nào, Compose dừng và báo lỗi thay vì chạy với giá trị mặc định. Khóa LiveKit trong `livekit/livekit.yaml` phải trùng với `LIVEKIT_API_KEY` và `LIVEKIT_API_SECRET`.

Nếu muốn Compose chạy luôn một container SQL Server (dùng cho thử nghiệm), thêm profile `bundled-sql`, đặt `MSSQL_SA_PASSWORD` và trỏ `DATABASE_URL` tới host `sqlserver`:

```bash
docker compose --profile bundled-sql up --build -d
```

Sau khi các container lên:

- Giao diện: <http://localhost:8080>
- API docs: <http://localhost:8000/docs>
- Tạo quản trị viên: `docker compose exec -it backend python create_admin.py`

Nếu vào phòng báo lỗi `JOIN_FAILURE`, trình duyệt không kết nối được tới LiveKit qua WebRTC. Khi mở trang từ máy khác trong mạng LAN, đặt `LIVEKIT_NODE_IP` trong `.env` bằng IP LAN của máy chạy Docker, rồi khởi động lại:

```bash
docker compose up -d --force-recreate livekit backend
```

Container SQL Server (khi bật profile `bundled-sql`) cần khoảng 2 GB RAM trở lên.

### Triển khai trong mạng LAN không có internet

Xem [OFFLINE.md](OFFLINE.md). Tài liệu mô tả cách chuẩn bị gói cài đặt ở máy có internet, chép sang máy nội bộ, và chạy bằng `start-lan.bat` trên Windows.

## Cấu hình

Các biến đọc từ `backend/.env` hoặc biến môi trường. Giá trị trong môi trường ghi đè file.

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `APP_ENV` | `development` | `production` bật kiểm tra secret, từ chối khởi động nếu còn giá trị mặc định |
| `DATABASE_URL` | chuỗi SQL Server trong `config.py` | Chuỗi kết nối cơ sở dữ liệu. SQLite dạng `sqlite:///đường/dẫn.db` dùng cho chạy thử |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | 20, 40 | Kích thước pool kết nối |
| `JWT_SECRET` | `change-me` | Khóa ký token. Production bắt buộc đổi, dài ít nhất 32 ký tự |
| `JWT_EXPIRE_MINUTES` | 720 | Thời hạn token đăng nhập (phút) |
| `ALLOW_SELF_REGISTER` | `true` | Giá trị khởi tạo cho tự đăng ký. Sau đó quản trị viên đổi trong cấu hình hệ thống |
| `LIVEKIT_URL` | `ws://localhost:7880` | Địa chỉ WebSocket của LiveKit mà trình duyệt kết nối tới |
| `LIVEKIT_API_URL` | `http://localhost:7880` | Địa chỉ API của LiveKit mà backend gọi tới |
| `LIVEKIT_API_KEY` | `devkey` | Key của LiveKit. Phải khớp `livekit.yaml` |
| `LIVEKIT_API_SECRET` | `devsecret` | Secret của LiveKit. Production bắt buộc đổi, dài ít nhất 32 ký tự |
| `RECORDINGS_PATH` | `./recordings` | Thư mục lưu file ghi hình trên máy chủ |
| `CORS_ORIGINS` | localhost:5173, 127.0.0.1:5173, localhost:8080 | Danh sách địa chỉ frontend được gọi API, dạng JSON |

Cấu hình trong trang Quản trị > Cấu hình hệ thống (lưu trong bảng `system_settings`, đổi ngay không cần khởi động lại):

| Khóa | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `company_name` | MeetHub | Tên hiển thị của cơ quan |
| `require_registration_approval` | true | Đăng ký mới phải được duyệt |
| `login_max_failures` | 5 | Số lần đăng nhập sai trước khi khóa tạm |
| `login_lock_minutes` | 15 | Thời gian khóa tạm (phút) |
| `recording_enabled` | true | Cho phép ghi hình |
| `recording_retention_days` | 0 | Số ngày giữ video đã lưu, 0 là giữ mãi |
| `max_devices` | 2 | Số thiết bị đăng nhập tối đa mỗi tài khoản, 0 là không giới hạn |
| `reminder_minutes` | 10 | Nhắc lịch trước giờ họp (phút), 0 là tắt |

## Tích hợp và giao thức

### REST API

Tất cả endpoint (trừ đăng nhập và đăng ký) cần header `Authorization: Bearer <token>`. Danh sách đầy đủ và schema có tại `/docs` khi backend chạy.

| Nhóm | Prefix | Ví dụ |
| --- | --- | --- |
| Xác thực, phiên | `/api/auth` | `POST /login`, `GET /me`, `GET /sessions`, `POST /logout` |
| Cuộc họp | `/api/meetings` | `POST` tạo, `GET /{code}`, `POST /{code}/join`, `POST /{code}/controls`, `POST /{code}/participants/{identity}/control` |
| Ghi chú, biên bản | `/api/meetings` | `GET/POST /{code}/notes`, `GET/PUT /{code}/minutes`, `GET /{code}/minutes/export` |
| Lịch định kỳ | `/api/series` | `POST`, `GET`, `DELETE /{id}` |
| Yêu cầu vào phòng | `/api/join-requests` | `GET /pending`, `POST /{id}/approve`, `POST /{id}/deny` |
| Bạn bè, gọi điện | `/api`, `/api/calls` | `GET /users/search`, `POST /friends/requests`, `POST /calls/{friend_id}` |
| Ghi hình | `/api` | `POST /meetings/{code}/recordings`, `GET /recordings`, `GET /recordings/{id}/file` |
| Tổ chức | `/api/org` | `GET /tree`, `GET /members` |
| Quản trị | `/api/admin` | `GET/PUT /settings`, `GET/POST /users`, `POST /org`, `GET /login-logs`, `GET /calls` |

### WebSocket `/ws`

Giao thức xác thực hai bước, token không nằm trên URL (để không bị ghi vào log truy cập của proxy):

1. Client mở `ws(s)://<host>/ws` không kèm tham số.
2. Trong vòng 10 giây, client gửi `{"type": "auth", "token": "<JWT>"}`.
3. Nếu token hợp lệ và phiên còn hoạt động, server trả `{"type": "ready"}` rồi bắt đầu gửi thông báo.
4. Nếu sai, hết hạn, không gửi tin auth, hoặc phiên đã bị thu hồi, server đóng kết nối với mã `4401`. Client không tự kết nối lại khi nhận mã này.

Client gửi chuỗi `ping` định kỳ để giữ kết nối qua proxy.

Các loại thông báo server gửi:

| `type` | Khi nào |
| --- | --- |
| `friend_request`, `friend_accepted` | Có lời mời kết bạn hoặc được chấp nhận |
| `meeting_invite` | Được mời vào cuộc họp (kể cả lịch định kỳ) |
| `meeting_reminder` | Sắp đến giờ họp (theo `reminder_minutes`) |
| `join_request`, `join_request_decided` | Có yêu cầu vào phòng cần duyệt, hoặc yêu cầu đã được quyết định |
| `call_invite`, `call_declined` | Có cuộc gọi đến, hoặc cuộc gọi bị từ chối |
| `registration_pending` | Có đăng ký mới cần phê duyệt (gửi tới quản trị viên) |

### Dữ liệu trong phòng (LiveKit data channel)

Chat và các tín hiệu trong phòng đi qua data channel của LiveKit, không lưu xuống cơ sở dữ liệu (trừ chat, vốn được ghi qua REST):

| Topic | Nội dung | Ai gửi |
| --- | --- | --- |
| `controls` | Trạng thái khóa của cả phòng | Người tổ chức |
| `hand` | Giơ tay, hạ tay, yêu cầu đồng bộ khi vào muộn | Mọi người (hạ tay của người khác: chỉ người tổ chức) |
| `reaction` | Phản ứng nhanh | Mọi người |

## Bảo mật

- **Mật khẩu**: băm bcrypt. Không lưu mật khẩu dạng rõ ở bất kỳ đâu.
- **Token**: JWT ký HS256, chứa `sub` (id người dùng) và `sid` (id phiên). Mỗi request kiểm tra phiên còn hoạt động, nên thu hồi phiên có hiệu lực ngay.
- **Phiên thiết bị**: bảng `user_sessions` lưu thiết bị, IP, thời điểm đăng nhập. Đổi mật khẩu thu hồi các phiên khác.
- **Chống dò mật khẩu**: bộ đếm đăng nhập sai lưu trong bảng `login_failures`, áp dụng cho mọi tiến trình và còn hiệu lực sau khi khởi động lại.
- **Kiểm tra secret khi khởi động**: xem `APP_ENV` ở phần cấu hình.
- **Quyền truy cập cuộc họp**: chỉ người được mời, người đã được duyệt, hoặc người tổ chức/trưởng phòng mới vào được phòng và xem ghi chú, biên bản, chat của phòng. Ghi chú cá nhân chỉ người viết xem được. Video đã lưu chỉ người quay xem được, kể cả quản trị viên.
- **Quyền trong phòng**: khóa micro, camera, chia sẻ, chat và đưa người ra khỏi phòng được kiểm soát ở máy chủ (LiveKit và API), không chỉ ở giao diện.
- **Bảo vệ khi truyền dữ liệu**: cần HTTPS trong môi trường thật. Xem mục triển khai.

## Vận hành

### Nhắc lịch, sinh lịch định kỳ, dọn video

Backend chạy ba vòng lặp nền khi khởi động:

| Việc | Chu kỳ | Ghi chú |
| --- | --- | --- |
| Gửi nhắc lịch | 30 giây | Chỉ đánh dấu nhắc một lần, nên chạy nhiều tiến trình vẫn không gửi trùng |
| Sinh buổi họp định kỳ | 1 giờ | Tạo các buổi trong 8 tuần tới theo giờ Việt Nam (`Asia/Ho_Chi_Minh`) |
| Xóa video quá hạn | 1 giờ | Theo `recording_retention_days` |

### Sao lưu và khôi phục

```bash
cd backend
python scripts\backup.py --dest D:\sao-luu-meethub
python scripts\restore.py --from D:\sao-luu-meethub\backup-<thời gian> --yes
```

Đường dẫn `--dest` và `--from` phải là đường dẫn tuyệt đối trên chính máy chạy SQL Server, không dùng ổ ánh xạ. Cách đặt lịch hằng ngày bằng Task Scheduler xem [BACKUP.md](BACKUP.md). Nhánh SQL Server của script chưa được kiểm thử tự động, nên nên thử khôi phục trên máy thử trước khi dựa vào nó.

### Nâng cấp phiên bản

1. Sao lưu cơ sở dữ liệu.
2. Cập nhật mã nguồn, cài thư viện mới (`pip install -r requirements.txt`).
3. Chạy `database.sql` trên SQL Server. Script chỉ thêm cột và bảng còn thiếu.
4. Khởi động lại backend.

## Kiểm thử

Bộ test chạy trên SQLite tạm, không cần SQL Server hay LiveKit:

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests -q
```

Bộ test hiện có 107 test, bao phủ: đăng ký và phê duyệt, cấu hình hệ thống, cơ cấu tổ chức, kết bạn, nhật ký, quy trình vào phòng và duyệt của trưởng phòng, ghi hình, chat, phiên thiết bị, xác thực WebSocket, kiểm tra secret, bộ đếm đăng nhập, điều khiển phòng và quyền LiveKit, ghi chú, biên bản, lịch định kỳ, nhắc lịch, sao lưu và khôi phục.

Frontend hiện chưa có test tự động. Kiểm tra bằng build:

```bash
cd frontend
npm run build
```

Các kiểm thử trình duyệt với LiveKit thật (chia sẻ màn hình, giơ tay, khóa quyền) đã làm thủ công trong quá trình phát triển, chưa được đưa thành test tự động.

## Cấu trúc thư mục

```
meeting-app/
├── README.md                    tài liệu này
├── database.sql                 tạo và nâng cấp bảng thủ công trên SQL Server (chạy lại an toàn)
├── docker-compose.yml           chạy toàn bộ hệ thống bằng Docker
├── .env.example                 mẫu biến môi trường cho Docker Compose
├── OFFLINE.md                   triển khai trong mạng LAN không có internet
├── BACKUP.md                    sao lưu và khôi phục
├── start-lan.bat                khởi động LiveKit, backend, frontend trên Windows (LAN)
├── livekit/
│   ├── livekit.yaml             cấu hình LiveKit cho Docker (key phải khớp .env)
│   └── livekit-local.yaml       cấu hình LiveKit chạy trực tiếp trên máy
├── backend/                     xem backend/README.md
└── frontend/                    xem frontend/README.md
```

## Giới hạn hiện tại và hướng phát triển

- **Một tiến trình backend.** Kết nối WebSocket được giữ trong bộ nhớ của từng tiến trình, nên thông báo realtime chỉ đến người kết nối vào đúng tiến trình đó. Hiện chỉ chạy một worker (`run.py` đã mặc định như vậy). Khi cần nhiều instance, cần chuyển hub sang Redis pub/sub. Sinh buổi định kỳ cũng chưa có khóa phân tán nên chỉ an toàn với một tiến trình.
- **Nhắc lịch qua WebSocket.** Người đang offline không nhận được nhắc lịch. Có thể bổ sung email hoặc thông báo đẩy.
- **Ghi hình phụ thuộc trình duyệt** của người ghi. Nếu người ghi đóng trang, mất mạng hoặc máy treo, bản ghi dừng tại thời điểm đó. Muốn ghi hình ổn định hơn nên dùng egress phía máy chủ, khi đó cần thêm Redis và container egress.
- **Trình duyệt cần hỗ trợ MediaRecorder** (Chrome, Edge). Safari trên iOS có thể không ghi được.
- **Chia sẻ màn hình và camera cần ngữ cảnh an toàn** (HTTPS hoặc localhost). Đây là yêu cầu của trình duyệt, không phải lỗi của ứng dụng.
- **Lịch định kỳ**: chưa sửa được chuỗi đã tạo, chưa bỏ riêng một buổi, chưa xuất `.ics`.
- **Bảng** được tạo bằng `create_all` và nâng cấp bằng `database.sql`. Khi phát triển thêm nên chuyển sang Alembic.
- **Chưa có refresh token.** Token hết hạn sau `JWT_EXPIRE_MINUTES`, người dùng đăng nhập lại.
- **File ghi hình** nằm trên ổ đĩa của máy chủ. Muốn lưu lâu dài nên đẩy lên object storage (S3, Azure Blob).
- **Bộ test chạy trên SQLite.** Trước khi triển khai nên chạy thử trên SQL Server thật và thử một buổi họp đầy đủ với LiveKit thật.

## Tài liệu chi tiết từng phần

- [backend/README.md](backend/README.md): kiến trúc backend, các module, vòng đời ứng dụng, phân quyền, test.
- [frontend/README.md](frontend/README.md): kiến trúc frontend, định tuyến, luồng phòng họp, giao diện và kiểm thử.
- [OFFLINE.md](OFFLINE.md): triển khai trong mạng LAN không có internet.
- [BACKUP.md](BACKUP.md): sao lưu và khôi phục.