# Sao lưu và khôi phục MeetHub

## 1. Sao lưu gồm những gì

- **Cơ sở dữ liệu**
  - SQL Server (production): file `.bak` qua `BACKUP DATABASE ... WITH INIT, CHECKSUM`.
  - SQLite (dev/test): bản sao nhất quán bằng sqlite backup API, có kiểm tra `PRAGMA integrity_check`.
- **Thư mục video** (`RECORDINGS_PATH`), trừ khi dùng `--skip-recordings`.
- **Không** sao lưu file `backend\.env`.

Mỗi lần chạy tạo một thư mục con `backup-YYYYMMDD-HHMMSS` gồm:

```
backup-20270101-020000\
  manifest.json      thời điểm, loại DB, tên DB, danh sách file + dung lượng, số video
  database\          file .bak (SQL Server) hoặc meeting.db (SQLite)
  recordings\        cây thư mục video (nếu không bỏ qua)
```

## 2. Sao lưu thủ công

Chạy từ thư mục `backend`:

```
python scripts\backup.py --dest D:\MeetHubBackup
python scripts\backup.py --dest D:\MeetHubBackup --skip-recordings
```

- Mã thoát `0` là thành công, `1` là lỗi.
- Script không kiểm tra dung lượng trống trước khi chạy.
- Script không tự xóa bản cũ.

## 3. Sao lưu hằng ngày bằng Windows Task Scheduler

1. Mở **Task Scheduler** > **Create Task...** (không dùng *Create Basic Task* vì không chỉnh được "Start in").
2. Tab **General**: đặt tên `MeetHub backup`. Chọn *Run whether user is logged on or not*. Nên dùng một tài khoản Windows riêng, có quyền đọc `backend` và ghi `D:\MeetHubBackup`.
3. Tab **Triggers**: *New...* > *Daily*, giờ `02:00`.
4. Tab **Actions**: *New...*
   - Program/script: `cmd.exe`
   - Add arguments: `/c "C:\Python312\python.exe scripts\backup.py --dest D:\MeetHubBackup >> D:\MeetHubBackup\backup.log 2>&1"`
   - **Start in**: `C:\meeting-app\backend` (bắt buộc, để script tìm `.env` và đường dẫn tương đối).
5. Tab **Settings**: bật *If the task fails, restart every...* và đặt *Stop the task if it runs longer than* 6 giờ.

Đặt `DATABASE_URL` và `RECORDINGS_PATH` trong `.env` bằng đường dẫn tuyệt đối để không phụ thuộc thư mục làm việc.

## 4. Khôi phục

1. **Dừng ứng dụng MeetHub** trước khi khôi phục.
2. Mở `manifest.json` trong bản sao cần dùng, kiểm tra `created_at`, `db_type`, `recording_count`.
3. Chạy từ thư mục `backend`:

```
python scripts\restore.py --from D:\MeetHubBackup\backup-20270101-020000
python scripts\restore.py --from D:\MeetHubBackup\backup-20270101-020000 --recordings-to D:\recordings --yes
```

- Script kiểm tra đủ file và đúng dung lượng trước khi làm bất cứ thay đổi nào.
- Nếu không có `--yes`, script hỏi; phải gõ đúng `yes` mới tiếp tục. Mọi câu trả lời khác là hủy, mã thoát `1`.
- `--recordings-to` mặc định là `RECORDINGS_PATH`. File video trùng tên bị ghi đè; video thừa không bị xóa.

Điều sẽ xảy ra với cơ sở dữ liệu:

- **SQLite**: file DB hiện tại được đổi tên thành `meeting.db.truoc-khoi-phuc-<thời gian>`, không bị xóa. Có thể đổi tên lại nếu cần.
- **SQL Server**: `RESTORE DATABASE ... WITH REPLACE` ghi đè DB hiện tại, không còn bản giữ lại. Nếu cần giữ dữ liệu hiện tại, hãy sao lưu trước.

4. Khởi động lại MeetHub, kiểm tra `/api/health` và đăng nhập thử.

## 5. SQL Server: đường dẫn và quyền

- `--dest` và `--from` phải là **đường dẫn tuyệt đối trên chính máy SQL Server**. Không dùng ổ ánh xạ như `Z:`, vì tiến trình dịch vụ SQL không thấy ổ đó. Nếu cần ổ mạng, dùng đường dẫn UNC và cấp quyền chia sẻ phù hợp.
- Tài khoản dịch vụ SQL Server (thường `NT Service\MSSQLSERVER`) cần quyền **Modify** trên thư mục đích để ghi `.bak`, và quyền **Read** khi khôi phục.
- Tài khoản trong `DATABASE_URL` cần quyền sao lưu (`db_backupoperator` hoặc `db_owner`). Khôi phục cần `db_owner`, `dbcreator` hoặc `sysadmin`.
- Khi khôi phục, script đặt DB ở `SINGLE_USER ... ROLLBACK IMMEDIATE`, nên các kết nối khác bị ngắt. Vì vậy phải dừng MeetHub trước.
- Không đặt thư mục sao lưu trong thư mục cài SQL Server hoặc thư mục dữ liệu DB.
- Cài thêm `pyodbc` chỉ cần trên máy chạy script với SQL Server. Bản SQLite không cần.

## 6. Ổ đĩa

- Trước mỗi lần chạy, kiểm tra dung lượng trống ít nhất bằng dung lượng DB cộng dung lượng video hiện có.
- Nên đặt bản sao trên ổ vật lý khác với ổ chứa DB và video. Đặt chung ổ thì hỏng ổ là mất cả hai.
- Nếu ổ đầy, lần sao lưu thất bại và để lại thư mục dở dang không có `manifest.json`. Script từ chối khôi phục thư mục như vậy. Bạn có thể xóa thư mục đó sau khi đã kiểm tra.
- Video tích lũy nhanh nên dung lượng tăng theo thời gian. Hãy theo dõi định kỳ.

## 7. Dọn bản cũ

- Script không tự xóa bản sao cũ.
- Nên giữ tối thiểu 7 bản gần nhất. Dọn thủ công, hoặc lập lịch dọn riêng sau khi đã chắc có bản mới hoàn chỉnh.

## 8. Bảo mật

- Không đưa `backend\.env` vào bản sao lưu công khai, không gửi qua email hoặc thư mục chia sẻ chung. File này chứa `JWT_SECRET` và mật khẩu DB.
- Bản sao DB chứa tài khoản, mật khẩu đã băm và lịch họp. Chỉ cấp quyền đọc thư mục sao lưu cho quản trị viên. Nên bật BitLocker cho ổ đích nếu có.
- Khi chuyển bản sao ra ngoài máy, hãy nén và đặt mật khẩu.

## 9. Kiểm thử

- Bộ test tự động `backend\tests\test_backup.py` chỉ kiểm thử nhánh SQLite.
- Nhánh SQL Server chưa được kiểm thử tự động. Trước khi tin cậy, hãy thử sao lưu rồi khôi phục vào một DB thử nghiệm trên máy có SQL Server thật.
