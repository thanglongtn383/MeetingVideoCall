# Frontend MeetHub

Tài liệu này mô tả phần giao diện: công nghệ, cấu trúc thư mục, định tuyến, cách gọi API và kết nối thời gian thực, luồng phòng họp, và cách chạy, build, triển khai. Tổng quan dự án nằm ở [README gốc](../README.md), còn API và WebSocket phía backend nằm ở [backend/README.md](../backend/README.md).

## Công nghệ

| Thư viện | Phiên bản (package.json) | Vai trò |
| --- | --- | --- |
| React, react-dom | ^18.3.1 | Giao diện |
| react-router-dom | ^6.28.0 | Định tuyến phía client |
| livekit-client | ^2.7.0 | Kết nối phòng LiveKit, track, data channel |
| @livekit/components-react | ^2.9.0 | Hook và thành phần giao diện LiveKit (`useParticipants`, `GridLayout`, `ParticipantTile`…) |
| @livekit/components-styles | ^1.1.0 | Kiểu mặc định của thành phần LiveKit |
| lucide-react | ^1.98.0 | Biểu tượng |
| Vite | ^5.4.11 | Máy chủ phát triển và build |
| @vitejs/plugin-react | ^4.3.4 | Plugin React cho Vite |

Không dùng thư viện UI bên ngoài, không dùng font hay CDN nào. Ứng dụng chạy được trong mạng LAN không có internet.

## Cấu trúc thư mục

```
frontend/
├── index.html
├── vite.config.js               cổng 5173, chuyển tiếp /api và /ws sang backend:8000
├── package.json
├── Dockerfile                   build bằng Node 20, phục vụ bằng nginx 1.27
├── nginx.conf                   phục vụ file tĩnh, chuyển tiếp /api và /ws sang backend:8000
└── src/
    ├── main.jsx                 gốc React: BrowserRouter, AuthProvider, nạp CSS
    ├── App.jsx                  khai báo route và bảo vệ đăng nhập
    ├── index.css                kiểu chung, biến màu, bố cục
    ├── features.css             kiểu cho các tính năng (1813 dòng, xem mục Kiểu dáng)
    ├── notes.css               kiểu cho ghi chú và biên bản
    ├── lib/                     tiện ích không có giao diện
    │   ├── api.js               gọi REST, lưu token, xử lý 401
    │   ├── auth.jsx             AuthProvider và hook useAuth
    │   ├── realtime.js          WebSocket /ws: xác thực, nhận thông báo, tự kết nối lại
    │   ├── roomSignals.js       topic dữ liệu trong phòng và hàm kiểm tra quyền LiveKit
    │   ├── recorder.js          ghi hình phòng họp bằng MediaRecorder, gửi từng đoạn 5 giây
    │   ├── screenRecorder.js    quay màn hình cá nhân, cùng cơ chế gửi từng đoạn
    │   ├── tracks.js            khóa và nhãn của track
    │   ├── org.js               dựng và duyệt cây đơn vị
    │   ├── format.js            định dạng ngày giờ, thời lượng, dung lượng
    │   └── id.js                sinh id phía client
    ├── components/              thành phần dùng chung
    │   ├── Layout.jsx           khung ứng dụng: thanh điều hướng, thông báo (toast)
    │   ├── Participants.jsx     danh sách người tham gia và các nút điều khiển của người tổ chức
    │   ├── Chat.jsx             khung chat trong phòng
    │   ├── NotesPanel.jsx       ghi chú cá nhân trong phòng
    │   ├── AccessWaiter.jsx     màn hình chờ khi đang chờ được duyệt vào phòng
    │   ├── JoinByCode.jsx       nhập mã phòng để vào
    │   ├── PendingApprovals.jsx danh sách yêu cầu vào phòng đang chờ duyệt
    │   ├── OrgTree.jsx          cây đơn vị
    │   ├── Modal.jsx            hộp thoại
    │   └── Elapsed.jsx          đồng hồ thời gian đã trôi qua
    └── pages/
        ├── AuthPage.jsx         đăng nhập và đăng ký (chế độ qua prop mode)
        ├── Dashboard.jsx        trang chính: lịch họp, mời họp, lịch định kỳ, nhắc lịch
        ├── Friends.jsx          bạn bè, lời mời, cây đơn vị, gọi điện
        ├── Room.jsx             phòng họp (748 dòng, xem mục Phòng họp)
        ├── Minutes.jsx          biên bản cuộc họp và xuất .docx
        ├── Recordings.jsx       video đã lưu và quay màn hình
        ├── Account.jsx          thông tin cá nhân, đổi mật khẩu, quản lý thiết bị
        ├── Admin.jsx            khung trang quản trị, chỉ hiện với quản trị viên
        └── admin/
            ├── SettingsPage.jsx       cấu hình hệ thống
            ├── UsersPage.jsx          quản lý tài khoản
            ├── ApprovalsPage.jsx      duyệt đăng ký
            ├── OrgPage.jsx            cơ cấu tổ chức
            ├── LoginLogsPage.jsx      nhật ký đăng nhập
            └── CallLogsPage.jsx       nhật ký cuộc gọi
```

## Định tuyến

`src/App.jsx` khai báo các route:

| Đường dẫn | Trang | Ghi chú |
| --- | --- | --- |
| `/login` | `AuthPage mode="login"` | Công khai |
| `/register` | `AuthPage mode="register"` | Công khai |
| `/` | `Dashboard` | Trong `Layout`, cần đăng nhập |
| `/friends` | `Friends` | |
| `/room/:code` | `Room` | Phòng họp |
| `/meetings/:code/minutes` | `Minutes` | Biên bản |
| `/recordings` | `Recordings` | |
| `/account` | `Account` | |
| `/admin` | `Admin`, chuyển tới `settings` | Chỉ quản trị viên |
| `/admin/settings`, `users`, `approvals`, `org`, `login-logs`, `call-logs` | Các trang quản trị | |
| `*` | chuyển về `/` | |

Các route trong `Layout` được bảo vệ: khi chưa có người dùng, chuyển sang `/login`. Các route `admin/*` kiểm tra `is_admin`.

## Xác thực và gọi API

### Lưu token

`lib/api.js` lưu JWT trong `localStorage` với khóa `meethub_token`. Hàm `getToken()`, `setToken(token)` đọc và ghi khóa này. Mọi thao tác truy cập `localStorage` được bọc trong `try/catch`.

### Hàm `api(path, options)`

- Gọi `fetch("/api" + path)`, tự gắn header `Authorization` khi có token và `Content-Type: application/json` khi có body.
- Trả `null` với phản hồi 204.
- Khi lỗi, ném `ApiError` với thông báo tiếng Việt (`errorMessage(status, data)`).
- Khi nhận 401 ở một request đã có token, và không phải request đăng nhập: gọi `endSession(message)`. Hàm này xóa token, lưu thông báo vào `sessionStorage` (khóa `meethub_flash`) rồi chuyển về `/login`. Trang đăng nhập đọc thông báo này bằng `peekFlashMessage()` và xóa bằng `clearFlashMessage()`.

`apiBlob(path)` tải file nhị phân (dùng cho video và file `.docx`). `apiUploadBlob(path, blob)` gửi blob lên (dùng khi ghi hình gửi từng đoạn).

### AuthProvider

`lib/auth.jsx` cung cấp `AuthProvider` và hook `useAuth()`. Provider gọi `GET /api/auth/me` khi khởi động nếu có token, giữ thông tin người dùng (gồm `is_admin`, đơn vị, trưởng đơn vị, cấu hình hệ thống như tên cơ quan và ghi hình có bật không), và cung cấp hàm đăng nhập, đăng xuất, cập nhật.

## Thời gian thực

### Kết nối WebSocket

`lib/realtime.js` quản lý một kết nối duy nhất cho cả ứng dụng:

1. `connectRealtime()` mở `ws://` hoặc `wss://` tới `/ws` trên cùng host. Không có token trên URL.
2. Khi `onopen`, gửi `{"type": "auth", "token": "..."}`.
3. Gửi chuỗi `ping` mỗi 25 giây để giữ kết nối qua proxy.
4. Khi `onmessage`, parse JSON và phát cho mọi listener.
5. Khi đóng kết nối: nếu mã là `4401` (xác thực thất bại) thì không kết nối lại. Các trường hợp khác thử lại sau 3 giây, nếu vẫn còn token.
6. `disconnectRealtime()` đóng kết nối và hủy bộ hẹn giờ.

`useRealtime(handler)` là hook đăng ký một listener, tự gỡ khi component unmount. Các trang đang dùng hook: `Layout` (thông báo toast), `Dashboard`, `Friends`, `PendingApprovals`, `ApprovalsPage`.

Các loại thông báo và ý nghĩa xem [backend/README.md](../backend/README.md#các-loại-thông-báo).

## Phòng họp

`pages/Room.jsx` là trang phức tạp nhất. Luồng chính:

1. Gọi `POST /api/meetings/{code}/join` để lấy token LiveKit và cấu hình. Nếu người dùng đang ở một phòng khác, server trả 409 và trang hiện thông báo xung đột. Người dùng có thể chọn đưa thiết bị kia ra, khi đó trang gọi lại với `?force=true`.
2. Nếu không có quyền vào, hiện `AccessWaiter` và gửi yêu cầu `request-access`. `AccessWaiter` kiểm tra trạng thái yêu cầu mỗi 3 giây cho đến khi được duyệt hoặc bị từ chối.
3. Khi có token, tạo `Room` của `livekit-client`, kết nối tới `LIVEKIT_URL` (qua `resolveServerUrl`), và hiển thị bằng `RoomLayout` dùng thành phần của `@livekit/components-react`.
4. Nhận và gửi tín hiệu qua data channel (xem dưới).

### Cấu trúc bên trong

| Thành phần (trong `Room.jsx`) | Vai trò |
| --- | --- |
| `Room` | Quản lý trạng thái: kết nối LiveKit, khóa phòng, danh sách giơ tay, phản ứng, ghi hình, các panel |
| `RoomLayout` | Bố cục lưới video, thanh điều khiển, panel bên |
| `CtrlButton` | Nút trên thanh điều khiển (bật/tắt micro, camera, chia sẻ, ghi hình, phản ứng, giơ tay) |
| `RaiseTile` | Bọc mỗi ô video để hiện viền sáng khi người đó đang giơ tay |
| `describeDisconnect`, `resolveServerUrl` | Dịch lý do mất kết nối và chuẩn hóa địa chỉ LiveKit |

`RaiseTile` dùng `useMaybeTrackRefContext` để lấy track của ô video. Không dùng prop `trackRef`, vì `GridLayout` truyền track qua context. Viền được vẽ bằng `outline` kết hợp hiệu ứng nhấp nháy, vì `box-shadow` bên trong bị video che.

### Tín hiệu trong phòng

Topic và nội dung được định nghĩa trong `lib/roomSignals.js` (`SIGNAL_TOPICS`), gửi bằng `publishSignal(room, topic, message)` dưới dạng JSON đã mã hóa, có độ tin cậy cao:

| Topic | Thông điệp | Người gửi | Xử lý |
| --- | --- | --- | --- |
| `controls` | `{controls}` | Người tổ chức | Người tham gia áp dụng trạng thái khóa của cả phòng |
| `hand` | `{type: "raise", raised}` | Mọi người | Cập nhật danh sách giơ tay. Người mới vào nhận tín hiệu từ người đang giơ tay |
| `hand` | `{type: "lower", target}` | Người tổ chức | Hạ tay của người khác |
| `hand` | `{type: "sync"}` | Người mới vào | Yêu cầu người khác gửi lại trạng thái giơ tay |
| `reaction` | `{emoji}` | Mọi người | Hiện phản ứng nổi trong 3 giây (`REACTION_LIFETIME_MS`) |

Bộ phản ứng gồm 👍 👏 ❤️ 😂 🎉 (hằng số `REACTIONS`).

`roomSignals.js` cũng có các hàm kiểm tra quyền khi nhận track và participant:

- `isHostIdentity(identity, hostId)`: nhận diện người tổ chức theo identity.
- `canPublishSource(participant, source)`: kiểm tra nguồn có được phép không. Danh sách quyền từ LiveKit chứa số (enum proto) nên hàm ánh xạ `PROTO_TRACK_SOURCE` và chấp nhận cả chuỗi lẫn số. Danh sách rỗng nghĩa là không được phép; `canPublish === false` cũng là không được phép.
- `sourceBlocked(participant, source)`: nguồn bị khóa riêng cho người này.

Lưu ý: LiveKit coi `can_publish_sources` rỗng là "cho phép tất cả". Frontend được viết để không suy ra như vậy, khớp với phía backend.

### Ghi hình

- `lib/recorder.js`: lớp `RoomRecorder` ghi các track của phòng bằng `MediaRecorder`, gửi từng đoạn `CHUNK_MS = 5000` ms lên `POST /api/recordings/{id}/chunks`, rồi gọi `stop`. `recordingSupported()` kiểm tra trình duyệt hỗ trợ.
- `lib/screenRecorder.js`: `startScreenRecording({onChunk, onError, onEnded})` quay màn hình bằng `getDisplayMedia`, dùng cùng cơ chế gửi đoạn. Dùng trong `Recordings.jsx`.
- Bản ghi bị gián đoạn (khi cuộc họp kết thúc hoặc trình duyệt dừng gửi giữa chừng) được backend đánh dấu `interrupted`. Trang `Recordings.jsx` hiển thị nhãn "Bị gián đoạn".

### Chia sẻ màn hình

`Room.jsx` kiểm tra `navigator.mediaDevices?.getDisplayMedia` để ẩn nút chia sẻ khi trình duyệt không hỗ trợ (`screenSupported`). Chia sẻ màn hình, camera và micro đều cần ngữ cảnh an toàn: HTTPS hoặc `localhost`. Nếu mở bằng `http://<IP LAN>`, các nút này sẽ không dùng được. Đây là giới hạn của trình duyệt, xem [OFFLINE.md](../OFFLINE.md).

## Kiểu dáng

Ba file CSS được nạp trong `main.jsx`, theo thứ tự:

1. `@livekit/components-styles`: kiểu mặc định của LiveKit.
2. `index.css`: biến màu, kiểu chung, bố cục.
3. `features.css`: kiểu cho từng tính năng (phòng họp, điều khiển, giơ tay, bảng quản trị, lịch, tổ chức...).
4. `notes.css`: kiểu riêng cho ghi chú và biên bản.

Các tính năng mới thường thêm vào `features.css`. Tên lớp CSS theo kiểu BEM nhẹ hoặc theo thành phần (ví dụ `.raised-pop`, `.host-controls .lock-row`, `.lk-participant-tile.tile-raised`).

Bố cục có breakpoint cho điện thoại. Thanh điều hướng dưới cùng (bottom tab bar) thay cho thanh bên ở màn hình hẹp.

## Chạy và build

### Phát triển

```bash
cd frontend
npm install
npm run dev
```

Vite chạy ở cổng 5173, lắng nghe trên mọi địa chỉ (`host: true`) để máy khác trong LAN truy cập được. `vite.config.js` chuyển tiếp:

- `/api` tới `http://localhost:8000`.
- `/ws` tới `ws://localhost:8000`, bật `ws: true`.

### Build

```bash
npm run build
```

Kết quả nằm ở `dist/`. Xem trước bản build: `npm run preview`.

Lệnh `npm run build` là kiểm tra chính của frontend hiện nay, vì chưa có test tự động.

### Docker

`Dockerfile` làm hai giai đoạn:

1. `node:20-alpine`: cài thư viện, chạy `npm run build`.
2. `nginx:1.27-alpine`: copy `nginx.conf` vào `/etc/nginx/conf.d/default.conf`, copy `dist/` vào `/usr/share/nginx/html`, lắng nghe cổng 80.

`nginx.conf` chuyển tiếp `/api/` và `/ws` (với nâng cấp kết nối và `proxy_read_timeout 3600s`) sang `http://backend:8000`. Các đường dẫn khác trả `index.html`, nên route phía client hoạt động khi tải lại trang. `client_max_body_size` là 10 MB, đủ cho các đoạn ghi hình 5 giây.

nginx chỉ lắng nghe HTTP. Khi đưa ra ngoài LAN, cần đặt một lớp HTTPS phía trước.

## Kiểm thử

Frontend chưa có bộ test tự động. Kiểm tra hiện tại gồm:

- `npm run build` phải thành công.
- Kiểm tra thủ công các luồng chính: đăng nhập, đặt lịch, vào phòng, chia sẻ màn hình, giơ tay, khóa quyền, ghi hình, biên bản.

Khi bắt đầu viết test, nên dùng Vitest và Testing Library cho `lib/` (đặc biệt `roomSignals.js`, `org.js`, `format.js`), rồi đến các component có logic.

## Giới hạn đã biết

- `features.css` (1813 dòng) và `pages/Room.jsx` (748 dòng) đã lớn. Nên tách thành các file nhỏ theo tính năng, ví dụ tách `RaiseTile`, `RoomLayout` và phần tín hiệu ra khỏi `Room.jsx`.
- Chưa có test tự động cho giao diện.
- Ghi hình phụ thuộc `MediaRecorder`. Một số trình duyệt trên iOS có thể không hỗ trợ.
- Chia sẻ màn hình và camera yêu cầu HTTPS hoặc `localhost`.
- Chưa có chế độ ngoại tuyến cho giao diện. Ứng dụng cần kết nối tới backend.
- `npm run build` báo bundle chính lớn hơn 500 kB. Có thể tách code theo route bằng `import()` động cho các trang quản trị và biên bản.
