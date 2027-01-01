# MeetHub: nền tảng họp trực tuyến nội bộ

Stack: FastAPI, SQL Server, React + Vite, LiveKit (SFU). Ghi hình chạy ngay trên trình duyệt của người ghi nên không cần egress hay Redis.

## Tính năng

### Tài khoản và đăng ký
- Đăng nhập bằng JWT, mật khẩu băm bcrypt, đổi mật khẩu.
- Đăng nhập sai nhiều lần sẽ bị khóa tạm thời. Số lần sai và thời gian khóa chỉnh được trong Cấu hình hệ thống. Mọi lần đăng nhập đều được ghi nhật ký.
- Đăng ký yêu cầu họ tên, tên đăng nhập, số điện thoại và phòng ban / cơ quan. Mặc định tài khoản mới chờ quản trị viên phê duyệt.
- Có thể tắt tự đăng ký (`ALLOW_SELF_REGISTER=false`) hoặc tắt bước phê duyệt trong Cấu hình hệ thống.

### Cơ cấu tổ chức
- Cây cơ quan và phòng ban, mỗi người thuộc một đơn vị. Có thể đánh dấu trưởng phòng.
- Quản trị viên thêm, đổi tên, chuyển và xóa đơn vị. Không xóa được đơn vị còn đơn vị con hoặc còn thành viên.

### Kết bạn
- Chọn đơn vị trên cây để xem thành viên, lọc theo trạng thái (chưa kết bạn, đã gửi lời mời, chờ chấp nhận, bạn bè).
- Tích chọn nhiều người để gửi lời mời cùng lúc. Kết quả hiện số lời mời đã gửi và lý do các người bị bỏ qua.
- Gọi trực tiếp (1-1) cho bạn bè, có thông báo cuộc gọi đến theo thời gian thực.

### Họp
- Mỗi cuộc họp có mã phòng là dãy 9 chữ số.
- Người được mời vào thẳng phòng. Người khác nhập mã phòng sẽ gửi yêu cầu vào phòng.
- Yêu cầu được duyệt bởi người tổ chức hoặc trưởng phòng của đơn vị người tổ chức và các đơn vị cấp trên. Người duyệt nhận thông báo và có thể duyệt ngay trên giao diện.
- Trong phòng: video, âm thanh, chia sẻ màn hình, chat có lưu lịch sử, danh sách người tham gia, đưa người ra khỏi phòng, kết thúc cuộc họp.

### Ghi hình và video đã lưu
- Mọi thành viên trong cuộc họp bấm "Ghi cuộc họp" để lưu bản ghi của riêng mình. Trình duyệt gửi từng đoạn 5 giây lên máy chủ và ghép thành một file webm.
- Mục "Video đã lưu" chỉ liệt kê video của chính bạn. Chỉ người quay xem, tải về và xóa được. Quản trị viên không xem được video của người khác.
- Quản trị viên đặt số ngày tự xóa video trong "Cấu hình hệ thống" (0 là giữ mãi mãi). Hệ thống kiểm tra mỗi giờ, hoặc quản trị viên bấm "Xóa ngay video quá hạn".
- Ai cũng có thể bấm "Bắt đầu quay màn hình" trong mục "Video đã lưu" để quay màn hình của mình. Video này chỉ người quay xem và xóa được, kể cả quản trị viên cũng không xem được. Cần bật tính năng ghi hình trong cấu hình hệ thống.
- Bấm quay màn hình mới khi đang có bản quay dở sẽ đánh dấu bản cũ là "Bị gián đoạn".
- Ghi hình dừng khi người ghi rời phòng, kết thúc cuộc họp hoặc đóng trang. Bản ghi đang chạy khi cuộc họp kết thúc được đánh dấu "Bị gián đoạn".

### Quản trị
- **Cấu hình hệ thống**: tên cơ quan, cho phép tự đăng ký, phê duyệt đăng ký, khóa đăng nhập tạm thời, bật/tắt ghi hình, số ngày tự xóa video đã lưu.
- **Tài khoản**: tạo tài khoản, tìm kiếm, sửa thông tin và đơn vị, khóa/mở khóa, cấp quyền quản trị, đặt lại mật khẩu.
- **Phê duyệt đăng ký**: duyệt hoặc từ chối đăng ký mới.
- **Cơ cấu tổ chức**: quản lý cây đơn vị và xem thành viên từng đơn vị.
- **Nhật ký đăng nhập**: xem nhật ký của tất cả tài khoản, lọc theo tài khoản và kết quả, có địa chỉ IP và trình duyệt. Mỗi người dùng tự xem nhật ký của chính mình ở mục Tài khoản.
- **Nhật ký cuộc gọi**: lọc theo từ khóa và khoảng ngày, xem người tham gia cùng giờ vào và giờ rời phòng.

## Chạy trên máy (không cần Docker)

### Yêu cầu

- Python 3.12 trở lên.
- Node.js 20 trở lên.
- SQL Server (Express hoặc Developer) đang chạy trên máy, có bật đăng nhập SQL hoặc Windows.
- ODBC Driver 18 for SQL Server (tải từ Microsoft).
- LiveKit server (tải `livekit-server` từ https://github.com/livekit/livekit/releases, hoặc `livekit-server.exe` trên Windows).

### Bước 1: Tạo hoặc nâng cấp database

Backend tự tạo database và bảng khi khởi động. Nếu database đã có từ phiên bản trước, mở `database.sql` trong SSMS hoặc Azure Data Studio rồi chạy toàn bộ. Script chỉ thêm những gì còn thiếu, chạy lại nhiều lần vẫn an toàn. Script này bổ sung cột phòng ban, số điện thoại, trạng thái phê duyệt, bảng cơ cấu tổ chức, nhật ký đăng nhập, người tham gia, yêu cầu vào phòng và cấu hình hệ thống. Bảng `recordings` cũng được chuyển sang cấu trúc mới.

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

Script hỏi tên đăng nhập, tên hiển thị và mật khẩu (tối thiểu 8 ký tự). Sau đó đăng nhập bằng tài khoản này, vào mục **Quản trị** trên thanh điều hướng để cấu hình hệ thống, tạo cơ cấu tổ chức và tạo các tài khoản còn lại. Tài khoản quản trị tạo bằng script không có số điện thoại hay đơn vị. Nên bổ sung hai thông tin này trong mục Tài khoản.

### Bước 4: Chạy LiveKit (để có video và âm thanh)

Mở một cửa sổ terminal khác, đứng ở thư mục gốc `meeting-app` và chạy:

```bash
livekit-server --config livekit/livekit-local.yaml --node-ip 127.0.0.1
```

File `livekit-local.yaml` dùng key `devkey` và secret `devsecret`, khớp với backend. Server chạy ở cổng 7880.

Chạy trên cùng máy thì `--node-ip 127.0.0.1` là đủ. Nếu muốn các máy khác trong mạng LAN vào họp, thay `127.0.0.1` bằng IP LAN của máy này. Hướng dẫn đầy đủ cho mạng LAN không có internet nằm trong `OFFLINE.md`.

### Bước 5: Chạy frontend

Mở một cửa sổ terminal khác:

```bash
cd frontend
npm install
npm run dev
```

Mở http://localhost:5173 trong trình duyệt. Vite tự chuyển tiếp `/api` và `/ws` sang backend ở cổng 8000.

## Chạy bằng Docker Compose

```bash
docker compose up --build
```

Sau khi các container lên:

- Giao diện: http://localhost:8080
- API docs: http://localhost:8000/docs
- SQL Server: localhost:1433, user `sa`, mật khẩu `YourStrong!Passw0rd`. Đổi mật khẩu này trước khi dùng thật. SQL Server 2022 cần khoảng 2 GB RAM trở lên.

Nếu vào phòng báo lỗi `JOIN_FAILURE`, trình duyệt không kết nối được tới LiveKit qua WebRTC. Khi mở trang từ máy khác trong mạng LAN, đặt IP LAN của máy chạy Docker rồi khởi động lại LiveKit:

```bash
LIVEKIT_NODE_IP=192.168.1.10 docker compose up -d livekit
```

Thay `192.168.1.10` bằng IP thật của máy bạn. Sau khi container chạy, tạo quản trị viên bằng `docker compose exec backend python create_admin.py`.

Bản ghi ghi hình được lưu trong volume `recordings` gắn với container backend.

## Cấu hình quan trọng

Các biến trong `backend/.env`:

| Biến | Ý nghĩa |
| --- | --- |
| `DATABASE_URL` | Chuỗi kết nối SQL Server |
| `JWT_SECRET` | Khóa ký token, đặt chuỗi ngẫu nhiên dài khi triển khai |
| `JWT_EXPIRE_MINUTES` | Thời hạn token đăng nhập |
| `ALLOW_SELF_REGISTER` | Giá trị mặc định cho tự đăng ký. Sau khi chạy, quản trị viên đổi trong Cấu hình hệ thống |
| `RECORDINGS_PATH` | Thư mục lưu file ghi hình trên máy chủ |
| `CORS_ORIGINS` | Danh sách địa chỉ frontend được phép gọi API |
| `LIVEKIT_URL`, `LIVEKIT_API_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | Kết nối tới LiveKit |

## Kiểm thử

Bộ test dùng SQLite tạm, không cần SQL Server hay LiveKit đang chạy:

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests -q
```

Bộ test bao phủ đăng ký và phê duyệt, cấu hình hệ thống, cơ cấu tổ chức, kết bạn hàng loạt, nhật ký đăng nhập và cuộc gọi, quy trình vào phòng bằng mã và phê duyệt của trưởng phòng, ghi hình, chat và các thao tác quản trị.

Frontend kiểm tra bằng build:

```bash
cd frontend
npm run build
```

## Cấu trúc thư mục

```
meeting-app/
├── database.sql              tạo database, bảng và nâng cấp bảng thủ công (chạy lại an toàn)
├── docker-compose.yml        chạy toàn bộ hệ thống bằng Docker
├── OFFLINE.md                hướng dẫn triển khai trong mạng LAN nội bộ không có internet
├── start-lan.bat             khởi động LiveKit, backend, frontend trên Windows (LAN)
├── livekit/
│   ├── livekit.yaml          cấu hình LiveKit server (dùng cho Docker)
│   └── livekit-local.yaml    cấu hình LiveKit server (chạy trực tiếp trên máy)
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
│       ├── models.py         User, OrgUnit, Friendship, Meeting, MeetingInvite, MeetingParticipant,
│       │                     JoinRequest, Recording, ChatMessage, SystemSetting, LoginLog
│       ├── schemas.py        Pydantic schemas
│       ├── settings_service.py  đọc, ghi cấu hình hệ thống
│       ├── org.py            cây đơn vị, người có quyền duyệt vào phòng
│       ├── serializers.py    chuyển model thành dữ liệu trả về API
│       ├── security.py       băm mật khẩu, JWT
│       ├── ratelimit.py      giới hạn số lần đăng nhập sai
│       ├── deps.py           lấy user hiện tại, kiểm tra quyền quản trị
│       ├── livekit_service.py token LiveKit, xóa phòng, đưa người ra khỏi phòng
│       ├── realtime.py       hub kết nối WebSocket theo user
│       └── routers/
│           ├── auth.py       đăng ký, đăng nhập, /me, đổi mật khẩu, danh sách đơn vị khi đăng ký
│           ├── admin.py      quản trị: tài khoản, phê duyệt, cấu hình, cơ cấu, nhật ký
│           ├── org.py        cây đơn vị và danh sách thành viên để kết bạn
│           ├── friends.py    tìm người, kết bạn (đơn lẻ và hàng loạt)
│           ├── meetings.py   tạo, lên lịch, vào phòng, chat, rời phòng, kết thúc
│           ├── access.py     yêu cầu vào phòng và phê duyệt của trưởng phòng
│           ├── calls.py      gọi 1-1, từ chối cuộc gọi
│           ├── recordings.py ghi hình, nhận dữ liệu, xem, tải, xóa
│           └── ws.py         endpoint /ws
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx, main.jsx
        ├── index.css, features.css
        ├── lib/              api, auth context, realtime (WebSocket), recorder (ghi hình trên trình duyệt),
        │                     org (xử lý cây đơn vị), format, id
        ├── components/       Layout (thanh điều hướng có icon, thông báo), OrgTree, Modal,
        │                     JoinByCode, AccessWaiter, PendingApprovals, Chat, Participants
        └── pages/            AuthPage, Dashboard, Friends, Room, Recordings, Account,
                              Admin (khung quản trị) và admin/: SettingsPage, UsersPage, ApprovalsPage,
                              OrgPage, LoginLogsPage, CallLogsPage
```

## Thiết kế cho quy mô 100 người

- Âm thanh và video đi qua LiveKit (SFU). Mỗi người chỉ upload một luồng, máy chủ phân phối cho những người khác. Cách này tránh bùng nổ băng thông của mesh P2P.
- Client bật `adaptiveStream` và `dynacast` để giảm chất lượng video tự động khi người xem không cần độ phân giải cao.
- `max_participants: 120` trong `livekit/livekit.yaml`. Nên benchmark trên phần cứng thật trước khi tăng.
- Chat gửi qua REST để lưu vào database, đồng thời phát qua data channel của LiveKit để người khác thấy ngay. Lịch sử được tải lại khi vào phòng (tối đa 200 tin gần nhất).
- Ghi hình chạy trên máy người tổ chức nên không tốn tài nguyên máy chủ media. Đổi lại, máy người ghi phải đủ mạnh và trình duyệt phải mở trong suốt buổi ghi.

## Giới hạn hiện tại và việc nên làm tiếp

- Ghi hình phụ thuộc trình duyệt của người ghi. Nếu người ghi đóng trang, mất mạng hoặc máy treo, bản ghi dừng ở thời điểm đó. Muốn ghi hình ổn định hơn nên dùng egress phía máy chủ, khi đó cần thêm Redis và container egress.
- Trình duyệt cần hỗ trợ MediaRecorder (Chrome, Edge). Safari trên iOS có thể không ghi được.
- WebSocket thông báo dùng bộ nhớ trong một process. Vì vậy backend chạy một worker. Khi cần nhiều instance, chuyển `realtime.py` sang Redis pub/sub. Giới hạn đăng nhập sai cũng chỉ có hiệu lực với một worker.
- Bảng được tạo bằng `create_all` và nâng cấp bằng `database.sql`. Khi lên production nên chuyển sang Alembic.
- Chưa có refresh token. Token hết hạn sau `JWT_EXPIRE_MINUTES`.
- Chưa có nhắc lịch (email/push) cho cuộc họp đã lên lịch.
- File ghi hình nằm trên ổ đĩa của máy chủ. Muốn lưu lâu dài nên đẩy lên object storage (S3, Azure Blob).
- Bộ test chạy trên SQLite, chưa kiểm thử trên SQL Server. Trước khi triển khai nên chạy thử trên SQL Server thật và thử một buổi họp đầy đủ với LiveKit thật.
- Cần đổi `JWT_SECRET`, mật khẩu SQL Server và cặp key LiveKit (`devkey`/`devsecret`) trước khi triển khai thật.
