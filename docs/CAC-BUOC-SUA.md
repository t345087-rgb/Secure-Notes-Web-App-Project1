# Học cách sửa từ bản 22412ac

Tất cả thay đổi dưới đây đã có trong mã nguồn đi kèm. Nếu mới bắt đầu, hãy chạy từng nhóm kiểm thử khi đọc đến phần tương ứng. Các số dòng cũ thuộc [app.py ở commit 22412ac](https://github.com/t345087-rgb/Secure-Notes-Web-App-Project1/blob/22412acba230e20c54ad49aabcedb372e1feaa91/app.py). Bản mới được chia theo nhiệm vụ để bạn tìm từng hàm nhanh hơn.

Để chạy từng nhóm trên PowerShell từ thư mục chứa app.py, sau khi đã cài thư viện theo README, dùng các lệnh cuối tài liệu.

## Bước 1. Xác định ai được cấp quyền quản trị

**Bản cũ.** Dòng 92 suy ra vai trò từ tên đăng ký. Dòng 77 kiểm tra role lưu lúc đăng nhập. Nếu quyền bị thu hồi sau đó, dữ liệu phiên có thể đã cũ.

**Bản sửa.** Đọc register trong app.py, create_account và register_commands trong accounts.py. Đăng ký công khai chỉ chuyển username và password. Mặc định as_admin là False. Lệnh create-admin chỉ chạy trên máy chủ và chỉ tạo tài khoản mới. Tên trùng không bao giờ biến tài khoản đang có thành quản trị viên.

**Tự kiểm tra.** Xem test_public_registration_only_creates_users và test_admin_access_redaction_and_revocation. Tài khoản thường nhận 403. Quyền bị thu hồi có hiệu lực ở yêu cầu kế tiếp. Bài học cần nhớ là cấp vai trò và kiểm tra vai trò là hai quyết định riêng.

## Bước 2. Bảo vệ khóa, phiên và dữ liệu quản trị

**Bản cũ.** Khóa ký nằm trong app.py. Trang quản trị lấy cả cột mật khẩu. Mã khởi chạy bật debug.

**Bản sửa.** init_env.py sinh khóa riêng cho từng bản cài. create_app dừng nếu thiếu khóa hoặc khóa quá ngắn. Tắt debug. Hàm start_session tạo mã phiên ngẫu nhiên, SQLite giữ giá trị băm SHA-256 của mã này và thời điểm hết hạn. Cookie có chữ ký giữ mã phiên cùng dữ liệu CSRF của Flask-WTF, không dùng role làm căn cứ cấp quyền. load_user đọc người dùng và vai trò từ SQLite. end_session thu hồi phiên trong DB, sau đó xóa cookie phiên.

Mã phiên ngẫu nhiên có độ dài 32 byte. Mật khẩu người dùng do con người chọn được xử lý riêng bằng bcrypt. Không dùng SHA-256 trực tiếp cho mật khẩu. Trang quản trị chỉ truy vấn thông tin quản lý tài khoản. Kiểm tra cả HTML trả về để xác nhận đã bỏ cột băm.

**Tự kiểm tra.** Xem test_logout_revokes_server_session, test_session_expiration và test_secret_rotation_invalidates_old_session. Thời hạn phiên là 30 phút kể từ lúc đăng nhập. Nếu khóa cũ từng được dùng ở nơi khác, người vận hành phải đổi khóa và khởi động lại nơi đó.

## Bước 3. Phân biệt CSRF và quyền sở hữu

**Bản cũ.** Dòng 61 và 154 cho phép xóa, đăng xuất bằng GET. Dòng 68 đã ràng buộc chủ sở hữu nhưng dòng 71 chuyển hướng cả khi xóa 0 dòng.

**Bản sửa.** Trong app.py, CSRFProtect áp dụng cho các biểu mẫu POST. Macro csrf_field trong templates/base.html đưa token vào form đăng ký, đăng nhập, thêm, xóa và đăng xuất. Không sửa URL cũ, chỉ đổi phương thức cho hai thao tác. delete_note lấy danh tính từ g.user, ràng buộc cả id và user_id ngay trong DELETE. Chỉ chuyển hướng khi xóa đúng một bản ghi.

| Ca kiểm thử | Kết quả đúng | Dữ liệu sau thao tác |
|---|---|---|
| GET đến chức năng xóa | HTTP 405 | Không thay đổi |
| POST thiếu hoặc sai token | HTTP 400 | Không thay đổi |
| A có token hợp lệ, không sở hữu bản ghi | HTTP 404 | B vẫn thấy bản ghi |
| A có token hợp lệ, sở hữu bản ghi | HTTP 303 | Chỉ ghi chú đích của A biến mất |

HTTP 404 được dùng chung khi ghi chú không tồn tại hoặc không thuộc người dùng. Với trang quản trị, HTTP 403 cho biết yêu cầu thiếu quyền. Nếu chỉ kiểm tra một yêu cầu thiếu token, ca đó chưa đánh giá được quyền sở hữu.

## Bước 4. Xử lý đăng nhập sai theo chu kỳ

Trong accounts.py, đọc authenticate theo thứ tự sau.

1. Tìm tài khoản bằng truy vấn tham số hóa. Kiểm tra bcrypt với giá trị dự phòng nếu không thể xác thực, để giảm chênh lệch xử lý.
2. Dùng một giao dịch ghi ngắn để đọc lại bộ đếm và cập nhật. Thao tác bcrypt chậm được thực hiện bên ngoài giao dịch ghi.
3. Lần sai thứ năm đặt thời điểm khóa sau 60 giây. Trong khi khóa, đăng nhập bị từ chối. Hết thời hạn, lần sai tiếp theo tính từ 1. Đăng nhập thành công đặt lại bộ đếm.
4. Giao diện dùng cùng mã 400 và thông báo cho các lần đăng nhập thất bại. Chi tiết khóa có trong trang quản trị và nhật ký máy chủ. Đăng ký mới hoặc tên trùng hợp lệ cùng trả về thông báo trung lập. Việc này giảm tín hiệu phân biệt, chưa chứng minh thời gian phản hồi hoàn toàn đồng nhất.

**Tự kiểm tra.** Xem test_lock_boundary_and_new_cycle. Bộ kiểm thử thay đồng hồ để đối chiếu giây thứ 59 và 60, không cần đợi một phút. Muốn minh họa trên lớp, dùng tài khoản mẫu và cho xem trạng thái trong cửa sổ quản trị riêng.

## Bước 5. Kiểm tra đầu vào và cách hiển thị

Đọc validate_account, add_note và templates/index.html. Tên đăng ký mới dài 3–40 ký tự, mật khẩu tối thiểu 15 ký tự, tối đa 72 byte UTF-8 theo giới hạn bcrypt. Chính sách áp dụng lúc tạo tài khoản mới. Ghi chú sau khi bỏ khoảng trắng hai đầu phải dài 1–2.000 ký tự. Server kiểm tra lại cả khi trình duyệt đã kiểm tra.

Dữ liệu SQL luôn được gắn bằng tham số. Jinja escape nội dung ghi chú trong ngữ cảnh văn bản HTML. Kiểm thử lưu chuỗi gồm dấu nháy, dấu & và thẻ định dạng vô hại, sau đó kiểm tra giá trị gốc trong SQLite cùng HTML đã escape.

## Bước 6. Chạy từng nhóm rồi chạy toàn bộ

Trong PowerShell, thư mục hiện tại phải chứa app.py và .venv.

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/test_roles.py
.\.venv\Scripts\python.exe -m pytest -v tests/test_notes.py
.\.venv\Scripts\python.exe -m pytest -v tests/test_auth.py
.\.venv\Scripts\python.exe -m pytest -v tests/test_config.py
.\.venv\Scripts\python.exe -m pytest -q
```

Mỗi test dùng tệp tạm biệt lập. Với macOS/Linux, kích hoạt môi trường ảo rồi thay đường dẫn .venv của Windows bằng python.

## Tài liệu đối chiếu

- [Flask – Cấu hình khóa ký](https://flask.palletsprojects.com/en/stable/config/#SECRET_KEY)
- [Flask – Bảo mật cookie và hiển thị HTML](https://flask.palletsprojects.com/en/stable/web-security/)
- [Flask-WTF – Bảo vệ CSRF](https://flask-wtf.readthedocs.io/en/latest/csrf/)
- [OWASP – Xác thực và khóa tài khoản](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP – Lưu mật khẩu](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [OWASP – Phân quyền](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
