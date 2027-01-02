# Hướng dẫn đóng gói và triển khai MeetHub bằng Docker trên máy khác

Tài liệu này dành cho người triển khai MeetHub lên một máy khác (máy chủ nội bộ) bằng Docker. Ứng dụng backend, frontend và LiveKit chạy trong container. SQL Server là SQL Server thật đã có trên máy đích, không chạy trong container.

Mục lục:

1. [Kiến trúc khi triển khai](#1-kiến-trúc-khi-triển-khai)
2. [Yêu cầu máy đích](#2-yêu-cầu-máy-đích)
3. [Đóng gói trên máy hiện tại](#3-đóng-gói-trên-máy-hiện-tại)
4. [Chuẩn bị SQL Server trên máy đích](#4-chuẩn-bị-sql-server-trên-máy-đích)
5. [Cấu hình trên máy đích](#5-cấu-hình-trên-máy-đích)
6. [Khởi chạy](#6-khởi-chạy)
7. [Kiểm tra sau triển khai](#7-kiểm-tra-sau-triển-khai)
8. [Cập nhật phiên bản](#8-cập-nhật-phiên-bản)
9. [Xử lý lỗi thường gặp](#9-xử-lý-lỗi-thường-gặp)

---

## 1. Kiến trúc khi triển khai

```
Máy đích (Docker)
├── container frontend   (nginx, cổng 8080)    ──► /api, /ws ──┐
├── container backend    (FastAPI, cổng 8000)  ◄───────────────┘
│       │                    │
│       │ DATABASE_URL       │ LIVEKIT_API_URL (nội bộ Docker)
│       ▼                    ▼
│   SQL Server thật     container livekit  (cổng 7880, 7881, UDP 50000-50100)
│   (trên máy đích            ▲
│    hoặc máy khác)          │ WebRTC từ trình duyệt
│                            │
└── volume recordings (video đã ghi)
```

- Trình duyệt của người dùng mở `http://<IP máy đích>:8080`.
- Backend kết nối SQL Server qua `DATABASE_URL` trong file `.env`.
- Trình duyệt kết nối trực tiếp tới LiveKit qua `LIVEKIT_URL` (`ws://<IP máy đích>:7880`), nên IP này phải là IP mà các máy người dùng truy cập được.

## 2. Yêu cầu máy đích

### Phần mềm

- Windows 10/11 với Docker Desktop (dùng WSL2), hoặc Linux với Docker Engine và plugin Docker Compose v2.
- Kiểm tra: `docker --version` và `docker compose version`.

### SQL Server

- Cài SQL Server (khuyến nghị 2019 trở lên; cấu hình mẫu trong dự án dùng image 2022).
- Bật **TCP/IP** trong SQL Server Configuration Manager, rồi khởi động lại dịch vụ SQL Server. Cổng nên cố định là 1433 (không dùng tên instance có cổng động như `SQLEXPRESS` trừ khi đã biết cổng).
- Chế độ xác thực **SQL Server and Windows Authentication mode** (Mixed Mode), và tài khoản SQL (ví dụ `sa`) đang bật.
- Tài khoản mà ứng dụng dùng phải có quyền trên database `MeetingDB`:
  - Nếu chưa có database: cần quyền tạo database (`dbcreator`). Backend sẽ tự tạo `MeetingDB` khi khởi động.
  - Nếu đã tạo sẵn `MeetingDB` (chạy `database.sql` trước): chỉ cần `db_owner` trên `MeetingDB`.
- Tường lửa Windows của máy SQL mở cổng 1433 TCP, chỉ cho phép IP của máy chạy Docker nếu được.

### Tường lửa của máy chạy Docker

| Cổng | Giao thức | Dùng cho |
| --- | --- | --- |
| 8080 | TCP | Giao diện web |
| 8000 | TCP | API (tùy chọn, để xem `/docs`) |
| 7880 | TCP | WebSocket của LiveKit |
| 7881 | TCP | WebRTC qua TCP dự phòng |
| 50000–50100 | UDP | Media WebRTC (video, âm thanh, chia sẻ màn hình) |

### Tài nguyên

- RAM và CPU đủ cho ba container (backend, frontend, LiveKit) và cho SQL Server nếu cài trên cùng máy. Số người dùng đồng thời quyết định nhu cầu; nên thử tải thực tế trước khi đưa vào sử dụng.
- Ổ đĩa: đủ chỗ cho thư mục video. Video ghi lại lưu trong volume Docker `recordings`.

### IP tĩnh

Máy chạy Docker nên có IP LAN cố định, vì trình duyệt cần địa chỉ này để kết nối LiveKit.

---

## 3. Đóng gói trên máy hiện tại

Có hai cách. Chọn cách 1 nếu máy đích có internet (để Docker tự build). Chọn cách 2 nếu máy đích không có internet.

### Cách 1: Đóng gói mã nguồn

Không đưa `node_modules`, file build, video, database tạm và **file `.env` thật** vào gói. Máy đích sẽ tự tạo `.env` riêng.

Trên Windows (PowerShell, chạy ở thư mục cha của `meeting-app`, Windows 10/11 có sẵn `tar`):

```powershell
tar -a -cf meeting-app.zip `
  --exclude=node_modules --exclude=__pycache__ --exclude=.pytest_cache `
  --exclude=dist --exclude=recordings --exclude=.env --exclude=*.db --exclude=*.log `
  meeting-app
```

Trên Linux hoặc macOS:

```bash
tar -czf meeting-app.tar.gz \
  --exclude=node_modules --exclude=__pycache__ --exclude=.pytest_cache \
  --exclude=dist --exclude=recordings --exclude=.env --exclude=*.db --exclude=*.log \
  meeting-app
```

Kiểm tra gói trước khi chuyển: gói không được chứa `.env`, `node_modules` hay `recordings`.

Các file cần có trong gói (đã có sẵn trong thư mục dự án):

- `docker-compose.yml`, `.env.example`, `database.sql`
- `livekit/livekit.yaml`
- `backend/` (gồm `Dockerfile`, `app/`, `scripts/`, `create_admin.py`, `requirements.txt`)
- `frontend/` (gồm `Dockerfile`, `nginx.conf`, `src/`, `package.json`, …)
- `README.md`, `note.md`, `OFFLINE.md`, `BACKUP.md`

### Cách 2: Đóng gói cả image Docker (máy đích không có internet)

Thực hiện trên máy hiện tại, có internet và Docker:

```bash
cd meeting-app
docker compose build
docker pull livekit/livekit-server:latest
docker save -o meethub-images.tar meeting-app-backend meeting-app-frontend livekit/livekit-server:latest
```

Tên image `meeting-app-backend` và `meeting-app-frontend` được Compose đặt theo tên thư mục `meeting-app`. Kiểm tra bằng `docker images` trước khi `docker save`.

Gói để chuyển sang máy đích gồm:

- `meethub-images.tar` (file image)
- Thư mục `meeting-app` không có `node_modules`, `recordings`, `.env` (như cách 1)

Trên máy đích:

```bash
docker load -i meethub-images.tar
```

Khi khởi động, dùng `--no-build` để Compose không cố build lại (xem mục 6).

---

## 4. Chuẩn bị SQL Server trên máy đích

### 4.1. Kiểm tra kết nối từ máy chạy Docker

Trên máy chạy Docker (PowerShell):

```powershell
Test-NetConnection <IP_may_SQL> -Port 1433
```

Kết quả `TcpTestSucceeded : True` là đạt. Nếu `False`, kiểm tra TCP/IP và tường lửa của máy SQL.

Nếu SQL Server nằm trên chính máy chạy Docker (Docker Desktop trên Windows), dùng tên `host.docker.internal` thay cho IP. SQL Server phải lắng nghe trên mọi địa chỉ IP (TCP/IP `IPAll`, cổng 1433).

### 4.2. Tạo database (tùy chọn)

Nếu bỏ qua, backend tự tạo `MeetingDB` và các bảng khi khởi động lần đầu. Nên chạy `database.sql` trước trong các trường hợp:

- Muốn tài khoản ứng dụng chỉ có quyền `db_owner` (không cần `dbcreator`).
- Đang nâng cấp từ một database đã tồn tại (xem mục 8).

Cách chạy: mở `database.sql` trong SSMS hoặc Azure Data Studio, kết nối bằng tài khoản có quyền quản trị, rồi chạy toàn bộ. Script chỉ thêm những gì còn thiếu, chạy lại nhiều lần vẫn an toàn.

### 4.3. Tạo tài khoản ứng dụng (tùy chọn)

Có thể dùng luôn `sa`, nhưng nên tạo tài khoản riêng có quyền hạn chế hơn. Ví dụ trong SSMS:

```sql
CREATE LOGIN meethub WITH PASSWORD = N'MAT_KHAU_MANH', CHECK_POLICY = ON;
CREATE DATABASE MeetingDB COLLATE Latin1_General_100_CI_AI;
GO
USE MeetingDB;
CREATE USER meethub FOR LOGIN meethub;
ALTER ROLE db_owner ADD MEMBER meethub;
```

Lệnh `CREATE DATABASE` chỉ cần khi `MeetingDB` chưa tồn tại. Nếu đã có, bỏ dòng đó. Khi để backend tự tạo database (không chạy `database.sql` trước), tài khoản cần thêm quyền `ALTER SERVER ROLE dbcreator ADD MEMBER meethub;`, và khi đó bỏ hai lệnh `CREATE DATABASE` và `CREATE USER` ở trên, vì backend sẽ tự làm.

---

## 5. Cấu hình trên máy đích

### 5.1. Giải nén gói

Giải nén vào một thư mục, ví dụ `C:\meeting-app`. Giữ tên thư mục là `meeting-app` để tên image và volume đồng nhất với hướng dẫn này.

### 5.2. Tạo file `.env`

Trong thư mục `meeting-app`, sao chép `.env.example` thành `.env` rồi sửa:

```bash
copy .env.example .env
```

Nội dung mẫu, kèm giải thích:

```env
# Chuỗi kết nối tới SQL Server thật của máy đích
DATABASE_URL=mssql+pyodbc://meethub:MAT_KHAU_MANH@192.168.1.20:1433/MeetingDB?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes

# Khóa ký token đăng nhập, tối thiểu 32 ký tự
JWT_SECRET=<chuỗi ngẫu nhiên>

# Khóa LiveKit, phải trùng với livekit/livekit.yaml
LIVEKIT_API_KEY=<khóa LiveKit>
LIVEKIT_API_SECRET=<secret LiveKit, tối thiểu 32 ký tự>

# IP LAN của MÁY CHẠY DOCKER (không phải IP máy SQL)
LIVEKIT_NODE_IP=192.168.1.10
```

Lưu ý khi điền `DATABASE_URL`:

- Nếu SQL Server nằm trên chính máy chạy Docker, thay `192.168.1.20` bằng `host.docker.internal`.
- Nếu tên instance có trong địa chỉ (`MAYSQL\SQLEXPRESS`), phải ghi đủ cổng. Nên dùng cổng cố định 1433 thay vì tên instance.
- Mật khẩu có ký tự đặc biệt phải được mã hóa trong URL: `@` thành `%40`, `#` thành `%23`, `%` thành `%25`, `/` thành `%2F`, `:` thành `%3A`. Ví dụ mật khẩu `Ab@12#x` được ghi là `Ab%4012%23x`.

Tạo khóa ngẫu nhiên cho `JWT_SECRET` và `LIVEKIT_API_SECRET`. Dùng image backend đã có sẵn, không cần cài Python trên máy đích:

```bash
docker run --rm --entrypoint python meeting-app-backend -c "import secrets; print(secrets.token_urlsafe(48))"
```

Nếu chưa có image (máy có internet, chưa build), dùng `python:3.12-slim` thay cho `meeting-app-backend`. Chạy lệnh hai lần để có hai khóa khác nhau.

Không dùng lại khóa của máy phát triển. Khi `APP_ENV=production` (đã cố định trong `docker-compose.yml`), backend từ chối khởi động nếu `JWT_SECRET` hoặc khóa LiveKit còn giá trị mặc định hoặc quá ngắn.

### 5.3. Đặt khóa LiveKit trong `livekit/livekit.yaml`

Mở `livekit/livekit.yaml`, sửa phần `keys` để khớp đúng với `.env`:

```yaml
keys:
  <LIVEKIT_API_KEY>: <LIVEKIT_API_SECRET>
```

Ví dụ: nếu `.env` có `LIVEKIT_API_KEY=meethubkey` và `LIVEKIT_API_SECRET=<chuỗi dài>`, file phải là `meethubkey: <chuỗi dài>`. Sai một ký tự thì video không hoạt động.

Không để giá trị `devkey: devsecret` của máy phát triển trong file này khi triển khai.

### 5.4. (Tùy chọn) Chạy SQL Server trong Docker

Chỉ dùng khi không có SQL Server thật, ví dụ để thử nghiệm. Khi đó:

- Đặt `MSSQL_SA_PASSWORD` trong `.env` (mật khẩu đủ mạnh, theo chính sách của SQL Server).
- Đặt `DATABASE_URL` trỏ tới host `sqlserver`: `mssql+pyodbc://sa:<MSSQL_SA_PASSWORD>@sqlserver:1433/MeetingDB?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes`
- Bật profile khi khởi chạy (mục 6).

---

## 6. Khởi chạy

Chạy trong thư mục `meeting-app`:

```bash
docker compose up --build -d
```

Khi dùng cách 2 (image đã nạp bằng `docker load`), dùng:

```bash
docker compose up --no-build -d
```

Khi bật SQL Server trong container (mục 5.4):

```bash
docker compose --profile bundled-sql up --build -d
```

Lần đầu build mất vài phút vì Docker tải image và cài thư viện. Kiểm tra trạng thái:

```bash
docker compose ps
```

Các container `backend`, `frontend`, `livekit` phải ở trạng thái `running`.

### Tạo quản trị viên đầu tiên

```bash
docker compose exec -it backend python create_admin.py
```

Nhập tên đăng nhập, tên hiển thị và mật khẩu (tối thiểu 8 ký tự) khi được hỏi. Đăng nhập bằng tài khoản này để vào mục **Quản trị**, cấu hình hệ thống và tạo cơ cấu tổ chức.

---

## 7. Kiểm tra sau triển khai

### 7.1. Log backend

```bash
docker compose logs backend --tail 50
```

Kết quả đúng có dòng `Application startup complete` và không có dòng lỗi. Các dòng không nên thấy:

- `Từ chối khởi động ở chế độ production`: còn secret mặc định hoặc quá ngắn (xem 5.2).
- `Không kết nối được database`: sai `DATABASE_URL` hoặc SQL Server không truy cập được (xem mục 9).

### 7.2. API

Trên máy chạy Docker (PowerShell):

```powershell
Invoke-RestMethod http://localhost:8000/api/health
```

Kết quả: `status : ok`.

### 7.3. Giao diện và đăng nhập

- Trên máy chạy Docker: mở `http://localhost:8080`.
- Trên máy khác trong mạng LAN: mở `http://<IP máy đích>:8080`.
- Đăng nhập bằng tài khoản quản trị vừa tạo.

### 7.4. Kiểm tra cuộc họp

1. Tạo một cuộc họp bằng tài khoản quản trị.
2. Mở thêm một trình duyệt (hoặc máy khác trong LAN) bằng tài khoản khác, vào phòng bằng mã.
3. Kiểm tra video và âm thanh hai chiều. Nếu không thấy hình, xem mục 9 (`JOIN_FAILURE`).

### 7.5. Giới hạn khi truy cập từ máy khác qua HTTP

Trình duyệt chỉ cho phép camera, micro và chia sẻ màn hình trên `https://` hoặc `http://localhost`. Khi người dùng truy cập bằng `http://<IP>:8080`, họ vào được phòng và nghe, nhưng không bật được camera, micro hoặc chia sẻ màn hình.

Cách xử lý hiện có: xem [OFFLINE.md](OFFLINE.md), Phần 3. Dự án này chưa có HTTPS trong cấu hình Docker. Nếu cần HTTPS cho toàn mạng, đặt một reverse proxy có TLS phía trước `frontend` và đổi `LIVEKIT_URL` sang `wss://` (việc này nằm ngoài gói hiện tại).

---

## 8. Cập nhật phiên bản

Thực hiện theo thứ tự này để không mất dữ liệu.

1. **Sao lưu database SQL Server.** Làm theo [BACKUP.md](BACKUP.md). Script `backend/scripts/backup.py` ghi file sao lưu bằng đường dẫn trên chính máy SQL Server, nên phải chạy đúng máy đó hoặc dùng SSMS (`BACKUP DATABASE MeetingDB TO DISK = ...`).
2. **Sao lưu video.** Video nằm trong volume Docker. Kiểm tra tên volume bằng `docker volume ls` (thường là `meeting-app_recordings`), rồi chạy:

   ```bash
   docker run --rm -v meeting-app_recordings:/data -v C:\meethub-backup:/backup --entrypoint tar meeting-app-backend czf /backup/recordings.tar.gz -C /data .
   ```

   Dùng chính image `meeting-app-backend` để không cần tải thêm image nào. Thư mục `C:\meethub-backup` phải tồn tại trước khi chạy.
3. **Chép mã nguồn mới vào thư mục cũ, nhưng giữ nguyên `.env` và `livekit/livekit.yaml` đã chỉnh.** Gói mới có thể ghi đè hai file này về giá trị mẫu.
4. **Chạy `database.sql`** nếu bản phát hành có thay đổi cấu trúc bảng (xem ghi chú phát hành). Script an toàn khi chạy lại.
5. **Build và khởi động lại:**

   ```bash
   docker compose up --build -d
   ```

6. Kiểm tra lại theo mục 7.

Nếu cần quay lại bản cũ: dừng container, khôi phục database từ bản sao lưu, rồi chạy phiên bản cũ.

---

## 9. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `required variable DATABASE_URL is missing` | Chưa có `.env` hoặc `.env` không nằm cạnh `docker-compose.yml` | Tạo `.env` ở thư mục `meeting-app` |
| Backend log: `Login failed for user` | Sai mật khẩu, tài khoản bị khóa, hoặc SQL không bật Mixed Mode | Kiểm tra tài khoản trong SSMS; đảm bảo Mixed Mode; mã hóa ký tự đặc biệt trong mật khẩu |
| Backend log: `Không kết nối được database` hoặc timeout | TCP/IP tắt, tường lửa chặn 1433, sai IP hoặc tên máy | Chạy `Test-NetConnection` (mục 4.1); bật TCP/IP, cổng 1433 |
| Backend log: `Cannot open database` | Tài khoản không có quyền trên `MeetingDB` | Cấp `db_owner` hoặc `dbcreator` (mục 4.3) |
| `host.docker.internal` không phân giải được trên Linux | Docker Engine cũ | Cần Docker 20.10 trở lên; `docker-compose.yml` đã có `host-gateway` |
| Backend thoát, log `Từ chối khởi động ở chế độ production` | Secret mặc định hoặc quá ngắn | Tạo khóa mới (mục 5.2), cập nhật `.env` và `livekit.yaml`, rồi `docker compose up -d` |
| Vào phòng báo `JOIN_FAILURE`, không có video | `LIVEKIT_NODE_IP` sai, chưa mở UDP 50000–50100, hoặc khóa LiveKit không khớp | Đặt đúng IP máy Docker; mở cổng; so khớp `livekit.yaml` với `.env`; `docker compose up -d --force-recreate livekit backend` |
| Không bật được camera/micro trên máy khác | Truy cập qua HTTP | Xem mục 7.5 |
| `docker compose build` lỗi tải gói | Máy không có internet | Dùng cách 2 trong mục 3 (`docker save` / `docker load`) |
| `port is already allocated` khi khởi chạy | Dịch vụ khác đang dùng 8080, 8000 hoặc 7880 | Đổi cổng bên trái trong `docker-compose.yml`, ví dụ `"8081:80"`, rồi khởi động lại |
| `the input device is not a TTY` khi tạo admin | Thiếu `-it` | Dùng `docker compose exec -it backend python create_admin.py` |
| Cần xem log của tất cả dịch vụ | — | `docker compose logs -f` |

Khi gặp lỗi không có trong bảng, gửi toàn bộ đầu ra của `docker compose ps` và `docker compose logs backend --tail 100` để kiểm tra.