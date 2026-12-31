# MeetHub: nền tảng họp trực tuyến

Stack: FastAPI, SQL Server, React + Vite, LiveKit (SFU) với egress để ghi hình.

## Tính năng

- Tài khoản: đăng nhập bằng JWT, mật khẩu băm bcrypt, đổi mật khẩu, khóa đăng nhập tạm thời sau 5 lần sai.
- Quản trị viên: tạo tài khoản, khóa/mở khóa, cấp/gỡ quyền quản trị, đặt lại mật khẩu cho người dùng.
- Có thể tắt tự đăng ký (`ALLOW_SELF_REGISTER=false`) để chỉ quản trị viên cấp tài khoản.
- Kết bạn: tìm người dùng theo tên đăng nhập hoặc tên hiển thị, gửi, chấp nhận, từ chối, hủy và xóa bạn.
- Gọi trực tiếp (1-1) cho bạn bè, có thông báo cuộc gọi đến theo thời gian thực qua WebSocket.
- Họp nhóm: tạo cuộc họp ngay hoặc lên lịch, mời bất kỳ người dùng nào, chia sẻ mã phòng.
- Trong phòng: video, âm thanh, chia sẻ màn hình, chat có lưu lịch sử (vào lại phòng vẫn thấy tin cũ), danh sách người tham gia, ghi hình và kết thúc cuộc họp.
- Người tổ chức có thể đưa một người tham gia ra khỏi phòng.

## Chạy trên máy (không cần Docker)

### Yêu cầu

- Python 3.12 trở lên.
- Node.js 20 trở lên.
- SQL Server (Express hoặc Developer) đang chạy trên máy, có bật đăng nhập SQL hoặc Windows.
- ODBC Driver 18 for SQL Server (tải từ Microsoft).
- LiveKit server (tải file `livekit-server` từ https://github.com/livekit/livekit/releases, hoặc `livekit-server.exe` trên Windows).

### Bước 1: Tạo database (tùy chọn)

Backend sẽ tự tạo database `MeetingDB` và các bảng khi khởi động. Nếu muốn tạo trước, mở `database.sql` trong SSMS hoặc Azure Data Studio rồi chạy toàn bộ.

Nếu database đã được tạo từ phiên bản trước, chạy lại `database.sql` cũng an toàn. Script sẽ thêm cột `is_admin` vào bảng `users` và tạo bảng `chat_messages` nếu chưa có.

### Bước 2: Cấu hình và chạy backend

```bash
cd backend
copy .env.example .env
```

Mở `backend/.env` và sửa `DATABASE_URL` cho đúng SQL Server trên máy:

- Đăng nhập SQL: `mssql+pyodbc://sa:MATKHAU@localhost:1433/MeetingDB?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes`
- Đăng nhập Windows: `mssql+pyodbc://@localhost/MeetingDB?driver=ODBC+Driver+18+for+SQL+Server&trusted_connection=yes&TrustServerCertificate=yes`

Nếu SQL Server dùng instance tên (ví dụ `SQLEXPRESS`), đổi `localhost` thành `localhost\SQLEXPRESS`.

Cài thư viện và chạy:

```bash
pip install -r requirements.txt
python run.py
```

Backend chạy tại http://localhost:8000, tài liệu API tại http://localhost:8000/docs.

### Bước 3: Tạo quản trị viên đầu tiên

Chạy một lần sau khi backend đã tạo bảng:

```bash
cd backend
python create_admin.py
```

Script hỏi tên đăng nhập, tên hiển thị và mật khẩu (tối thiểu 8 ký tự). Sau đó đăng nhập bằng tài khoản này và vào mục **Quản trị** trên thanh điều hướng để tạo các tài khoản còn lại.

### Bước 4: Chạy LiveKit (để có video và âm thanh)

Mở một cửa sổ terminal khác, đứng ở thư mục gốc `meeting-app` và chạy:

```bash
livekit-server --config livekit/livekit-local.yaml --node-ip 127.0.0.1
```

File `livekit-local.yaml` dùng key `devkey` và secret `devsecret`, khớp với backend. Server chạy ở cổng 7880, không cần Redis.

Chạy trên cùng máy thì `--node-ip 127.0.0.1` là đủ. Nếu muốn các máy khác trong mạng LAN vào họp, thay `127.0.0.1` bằng IP LAN của máy này.

Tính năng ghi hình cần egress và Redis, chỉ có trong chế độ Docker. Các tính năng khác (chat, chia sẻ màn hình, họp nhóm) vẫn hoạt động.

### Bước 5: Chạy frontend

Mở một cửa sổ terminal khác:

```bash
cd frontend
npm install
npm run dev
```

Mở http://localhost:5173 trong trình duyệt. Vite tự chuyển tiếp `/api` và `/ws` sang backend ở cổng 8000.

Để thử với máy khác trong cùng mạng LAN, xem hướng dẫn trong `OFFLINE.md`.

## Chạy bằng Docker Compose

```bash
docker compose up --build
```

Sau khi các container lên:

- Giao diện: http://localhost:8080
- API docs: http://localhost:8000/docs
- SQL Server: localhost:1433, user `sa`, mật khẩu `YourStrong!Passw0rd`. Đổi mật khẩu này trước khi dùng thật. SQL Server 2022 cần khoảng 2 GB RAM trở lên.

Nếu vào phòng báo lỗi `JOIN_FAILURE`, trình duyệt không kết nối được tới LiveKit qua WebRTC. Khi chạy trên cùng máy, mặc định `127.0.0.1` là đủ. Khi mở trang từ máy khác trong mạng LAN, đặt IP LAN của máy chạy Docker rồi khởi động lại LiveKit:

```bash
LIVEKIT_NODE_IP=192.168.1.10 docker compose up -d livekit
```

Thay `192.168.1.10` bằng IP thật của máy bạn. Sau khi container chạy, tạo quản trị viên bằng `docker compose exec backend python create_admin.py`.

## Cấu hình quan trọng

Các biến trong `backend/.env`:

| Biến | Ý nghĩa |
| --- | --- |
| `DATABASE_URL` | Chuỗi kết nối SQL Server |
| `JWT_SECRET` | Khóa ký token, đặt chuỗi ngẫu nhiên dài khi triển khai |
| `ALLOW_SELF_REGISTER` | `true` cho phép người dùng tự đăng ký. Đặt `false` khi công ty tự quản lý tài khoản |
| `CORS_ORIGINS` | Danh sách địa chỉ frontend được phép gọi API |
| `LIVEKIT_URL`, `LIVEKIT_API_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | Kết nối tới LiveKit |

## Kiểm thử

Bộ test dùng SQLite tạm, không cần SQL Server hay LiveKit đang chạy:

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests -q
```

Bộ test bao phủ đăng ký, đăng nhập, khóa đăng nhập, đổi mật khẩu, tìm bạn và mời họp, lịch sử chat và quyền truy cập, đưa người tham gia ra khỏi phòng, và các thao tác quản trị viên.

## Cấu trúc thư mục

```
meeting-app/
├── database.sql              script tạo database, bảng và nâng cấp bảng thủ công
├── docker-compose.yml        chạy toàn bộ hệ thống bằng Docker
├── OFFLINE.md                hướng dẫn triển khai trong mạng LAN nội bộ không có internet
├── start-lan.bat             khởi động LiveKit, backend, frontend trên Windows (LAN)
├── livekit/
│   ├── livekit.yaml          cấu hình LiveKit server (dùng cho Docker)
│   ├── livekit-local.yaml    cấu hình LiveKit server (chạy trực tiếp trên máy)
│   └── egress.yaml           cấu hình egress (ghi hình, dùng cho Docker)
├── backend/
│   ├── run.py                khởi động backend (python run.py)
│   ├── create_admin.py       tạo quản trị viên đầu tiên
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt  thư viện cho bộ test
│   ├── .env.example          mẫu cấu hình, sao chép thành .env
│   ├── tests/                bộ test tự động (pytest)
│   └── app/
│       ├── main.py           khởi tạo FastAPI, lifespan, CORS
│       ├── config.py         cấu hình đọc từ .env và biến môi trường
│       ├── database.py       engine SQL Server, session, tự tạo DB
│       ├── models.py         User, Friendship, Meeting, MeetingInvite, Recording, ChatMessage
│       ├── schemas.py        Pydantic schemas
│       ├── security.py       băm mật khẩu, JWT
│       ├── ratelimit.py      giới hạn số lần đăng nhập sai
│       ├── deps.py           lấy user hiện tại, kiểm tra quyền quản trị
│       ├── livekit_service.py token LiveKit, egress, xóa phòng, đưa người ra khỏi phòng
│       ├── realtime.py       hub kết nối WebSocket theo user
│       └── routers/
│           ├── auth.py       đăng ký, đăng nhập, /me, đổi mật khẩu
│           ├── admin.py      quản lý người dùng (chỉ quản trị viên)
│           ├── friends.py    tìm người, kết bạn
│           ├── meetings.py   tạo, lên lịch, tham gia, chat, đưa người ra, ghi hình, kết thúc
│           ├── calls.py      gọi 1-1, từ chối cuộc gọi
│           └── ws.py         endpoint /ws
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx, main.jsx
        ├── index.css, features.css
        ├── lib/              api, auth context, realtime (WebSocket), id
        ├── components/       Layout (thanh điều hướng, thông báo), Chat, Participants
        └── pages/            AuthPage, Dashboard, Friends, Room, Account, Admin
```

## Thiết kế cho quy mô 100 người

- Âm thanh và video đi qua LiveKit (SFU). Mỗi người chỉ upload một luồng, máy chủ phân phối cho những người khác. Cách này tránh bùng nổ băng thông của mesh P2P.
- Client bật `adaptiveStream` và `dynacast` để giảm chất lượng video tự động khi người xem không cần độ phân giải cao.
- `max_participants: 120` trong `livekit/livekit.yaml`. Có thể tăng nếu cần, nhưng nên benchmark trên phần cứng thật trước khi làm.
- Chat gửi qua REST để lưu vào database, đồng thời phát qua data channel của LiveKit để người khác thấy ngay. Lịch sử được tải lại khi vào phòng (tối đa 200 tin gần nhất).
- Connection pool SQL Server: `db_pool_size` và `db_max_overflow` trong config.

## Giới hạn hiện tại và việc nên làm tiếp

- WebSocket thông báo dùng bộ nhớ trong một process. Vì vậy backend chạy một worker. Khi cần nhiều instance, chuyển `realtime.py` sang Redis pub/sub.
- Giới hạn đăng nhập sai lưu trong bộ nhớ, cũng chỉ có hiệu lực với một worker.
- Tạo bảng bằng `create_all`. Khi lên production nên dùng Alembic để quản lý migration.
- Chưa có refresh token. Token hết hạn sau `JWT_EXPIRE_MINUTES`.
- Chưa có nhắc lịch (email/push) cho cuộc họp đã lên lịch.
- Bản ghi ghi hình được lưu trong volume `recordings` của container egress (Docker). Muốn lưu lâu dài nên đẩy lên object storage (S3, Azure Blob).
- Bộ test chạy trên SQLite, chưa kiểm thử trên SQL Server. Trước khi triển khai nên chạy thử trên SQL Server thật.
- Cần đổi `JWT_SECRET`, mật khẩu SQL Server và cặp key LiveKit (`devkey`/`devsecret`) trước khi triển khai thật.
