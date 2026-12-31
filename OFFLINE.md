# Triển khai nội bộ không có Internet

Dự án không gọi ra internet khi chạy: không dùng CDN, font từ mạng, hay API bên ngoài. Toàn bộ kết nối đi qua mạng LAN nội bộ. Điều cần làm là chuẩn bị đầy đủ thư viện và phần mềm trên máy có Internet, rồi chép sang máy nội bộ.

## Phần 1: Chuẩn bị trên máy có Internet (làm một lần)

### 1. Tải các phần mềm cài đặt

- Python 3.12 (Windows installer 64-bit)
- Node.js 20 LTS (Windows installer)
- ODBC Driver 18 for SQL Server (file `.msi`)
- SQL Server Express hoặc Developer (file cài đặt đầy đủ)
- File `livekit-server.exe` đã có trong thư mục `livekit/` của dự án

### 2. Tải thư viện Python dưới dạng wheel

Mở Command Prompt tại thư mục `backend`:

```
pip download -r requirements.txt -d wheels --platform win_amd64 --python-version 3.12 --only-binary=:all:
```

Nếu lệnh báo không tìm thấy wheel cho một gói, bỏ tham số `--only-binary=:all:` và chạy lại. Khi đó pip sẽ tải cả gói nguồn.

### 3. Cài và build frontend

```
cd frontend
npm install
npm run build
```

Sau bước này, thư mục `frontend/node_modules` có đủ thư viện. Lưu ý: đây là bản Windows, phải chép sang máy Windows nội bộ.

### 4. Chép toàn bộ dự án sang máy nội bộ

Chép cả thư mục `meeting-app` (gồm `backend/wheels`, `frontend/node_modules` và các file cài đặt) bằng USB hoặc ổ cứng.

## Phần 2: Cài đặt trên máy nội bộ (không có Internet)

### 1. Cài phần mềm nền

Cài theo thứ tự: Python 3.12, Node.js 20, ODBC Driver 18, SQL Server. Khi cài Python, tick **Add python.exe to PATH**.

### 2. Cài thư viện Python từ thư mục wheels

```
cd backend
pip install --no-index --find-links wheels -r requirements.txt
```

Tham số `--no-index` ngăn pip cố kết nối internet.

### 3. Cấu hình backend

Sao chép `backend\.env.example` thành `backend\.env`, sửa `DATABASE_URL` cho đúng SQL Server trên máy. Giữ nguyên `LIVEKIT_URL=ws://localhost:7880` và `LIVEKIT_API_URL=http://localhost:7880`.

### 4. Cấu hình IP tĩnh cho máy chạy server

Đặt IP tĩnh cho máy chạy dự án, ví dụ `192.168.1.10`, để địa chỉ không đổi sau khi khởi động lại. Nếu IP đổi, LiveKit phải chạy lại với IP mới.

### 5. Mở cổng trên tường lửa Windows

Mở Command Prompt bằng quyền **Run as administrator** và chạy:

```
netsh advfirewall firewall add rule name="MeetHub TCP" dir=in action=allow protocol=TCP localport=5173,8000,7880,7881
netsh advfirewall firewall add rule name="MeetHub UDP" dir=in action=allow protocol=UDP localport=50000-50100
```

Các cổng cần mở:
- TCP: `5173` (frontend), `8000` (backend), `7880`, `7881` (LiveKit)
- UDP: `50000-50100` (truyền video và âm thanh)

### 6. Chạy hệ thống

Mỗi lệnh chạy ở một cửa sổ terminal riêng, đứng ở thư mục gốc `meeting-app`:

**LiveKit** (thay `192.168.1.10` bằng IP tĩnh của máy này):
```
.\livekit\livekit-server.exe --config livekit\livekit-local.yaml --node-ip 192.168.1.10
```

**Backend**:
```
cd backend
python run.py
```

**Frontend**:
```
cd frontend
npm run dev
```

Cấu hình `frontend/vite.config.js` đã có `host: true` và `allowedHosts: true`, nên máy khác trong mạng truy cập được mà không cần thêm tham số.

Trên máy khác trong cùng mạng, mở `http://192.168.1.10:5173`.

**Hoặc chạy cả ba bằng một lệnh** (sau khi đã làm các bước trên, thay IP bằng IP tĩnh của máy):
```
start-lan.bat 192.168.1.10
```
Script mở ba cửa sổ: LiveKit, Backend và Frontend.

## Phần 3: Camera và micro trên mạng nội bộ

Trình duyệt chỉ cho phép dùng camera và micro trên `localhost` hoặc trang HTTPS. Khi mở bằng IP dạng `http://192.168.1.10:5173`, trình duyệt sẽ chặn và cuộc họp không có video, âm thanh.

Có hai cách:

**Cách 1 (nhanh, dùng cho Chrome hoặc Edge trên từng máy):**
1. Mở `chrome://flags/#unsafely-treat-insecure-origin-as-secure` (Edge: `edge://flags/...`).
2. Điền `http://192.168.1.10:5173` vào ô, chọn **Enabled**.
3. Khởi động lại trình duyệt.

Cách này phải làm trên từng máy khách. Điền đúng địa chỉ đang dùng trên thanh địa chỉ, kể cả cổng `:5173`. Khi vào phòng họp, nếu trang chưa đúng cấu hình, giao diện sẽ hiện cảnh báo kèm địa chỉ cần điền.

**Nếu vẫn không có video hoặc người khác không thấy hình:** kiểm tra theo thứ tự sau.
- Lệnh LiveKit dùng đúng IP tĩnh của máy chạy server (`--node-ip`), và IP đó không đổi.
- Đã chạy hai lệnh `netsh` ở Phần 2. Nếu thiếu cổng UDP `50000-50100`, kết nối vẫn có nhưng video và âm thanh không truyền được.
- Từ máy khách chạy `ping 192.168.1.10` (thay bằng IP server) để chắc hai máy thấy nhau.

**Cách 2 (chính thức, cho nhiều máy):** tạo chứng chỉ TLS nội bộ và bật HTTPS cho Vite. Cần chuẩn bị trước bằng `npm install -D @vitejs/plugin-basic-ssl` ở máy có Internet, rồi chép sang. Mình có thể hướng dẫn chi tiết nếu bạn cần.

## Phần 4: Kiểm tra hệ thống hoạt động offline

1. Ngắt cáp Internet hoặc tắt Wi-Fi ra ngoài trên máy chạy server.
2. Giữ mạng LAN nội bộ.
3. Đăng nhập hai tài khoản trên hai máy khác nhau, kết bạn, gọi nhau và họp nhóm.
4. Kiểm tra chat, chia sẻ màn hình, và âm thanh.

## Lưu ý

- Không dùng Docker trong môi trường offline trừ khi đã nạp sẵn image bằng `docker save` và `docker load`. Cách không dùng Docker đơn giản hơn.
- Không dùng `npm install` hoặc `pip install` trực tiếp trên máy offline, vì sẽ lỗi do không có mạng.
- Nếu sau này cập nhật thư viện, phải lặp lại Phần 1 trên máy có Internet.
