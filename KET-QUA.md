# Kết quả kiểm thử Secure Notes

## Kiểm thử tự động trên Windows

Ngày 16/12/2026, **29/29 ca kiểm thử đều đạt trong 2,69 giây** trên Windows (`win32`). Không có ca nào thất bại hoặc bị bỏ qua. Môi trường chạy gồm Python 3.12.6, pytest 9.2.0 và pluggy 1.7.0.

[Nhật ký pytest trên Windows](pytest.txt) được trích từ đầu ra của `CHAY-TEST-WINDOWS.cmd` tại `D:\SecureWebProject`. Tệp gốc có tên `pytest-windows-20261216-172220-041709.txt`.

| Tệp | Số ca đạt | Phạm vi |
|---|---:|---|
| `tests/test_auth.py` | 7 | Khóa đăng nhập, thông báo lỗi, đăng ký trùng tên, giới hạn UTF-8, salt, truy vấn SQL và bộ đếm theo tài khoản |
| `tests/test_config.py` | 6 | Khởi tạo khóa, cấu hình HTTP và HTTPS, cookie, nhập dữ liệu cũ và hoàn tác khi vi phạm khóa ngoại |
| `tests/test_notes.py` | 7 | Quyền sở hữu ghi chú, hiển thị văn bản HTML, phương thức GET, CSRF, quyền của khách và độ dài ghi chú |
| `tests/test_roles.py` | 6 | Quyền khi đăng ký, tạo quản trị viên qua CLI, thu hồi quyền, đăng xuất, hết hạn phiên và thay khóa ký |
| `tests/test_security_fixes.py` | 3 | Bản ghi mật khẩu hỏng, ghi chú nhiều dòng đúng 2.000 ký tự và tiêu đề `Allow` trong phản hồi HTTP 405 |
| **Tổng** | **29** | **29 đạt, 0 thất bại, 0 bỏ qua** |

Để chạy lại trên Windows sau khi cài các thư viện trong `requirements-dev.txt`, mở PowerShell trong thư mục chứa `app.py` và chạy lệnh sau.

```powershell
.\.venv\Scripts\python.exe -m pytest -v --color=no
```

## Kiểm tra bổ sung trên Linux

Ngày 16/12/2026, cùng 29 ca kiểm thử đã đạt trong 0,61 giây trên Linux với Python 3.12.16, Flask 3.1.3 và pytest 9.2.0 tại commit [`a8fbef4`](https://github.com/t345087-rgb/Secure-Notes-Web-App-Project1/commit/a8fbef49df352b9f8ef70d6c8992a8c8d6ee096c). Danh sách ca kiểm thử khớp với nhật ký Windows. Nhật ký Windows không ghi mã commit.

Các bước kiểm tra giao diện và HTTPS dưới đây chạy trên Linux với tài khoản mẫu và cơ sở dữ liệu SQLite tạm. Ứng dụng dùng bcrypt cost 12 khi chạy giao diện. Bộ kiểm thử tự động dùng cost 4 và vẫn bật CSRF.

### Kiểm tra trên Chromium

Ứng dụng chạy trên `127.0.0.1` bằng `python app.py` trong thư mục tạm. Tài khoản quản trị được tạo qua CLI. Các kiểm tra sau đã đạt trên Chromium 158.0.8127.0.

- Người dùng thường đăng ký, đăng nhập, lưu và xóa ghi chú, sau đó đăng xuất.
- Ghi chú nhiều dòng đúng 2.000 ký tự được lưu thành công. Máy chủ trả HTTP 303 và nội dung hiển thị khớp với văn bản đã nhập.
- Người dùng thường truy cập `/admin` nhận HTTP 403. Quản trị viên xem được danh sách tài khoản mà không thấy giá trị băm mật khẩu.
- Ở chiều rộng 390 px, trang chủ, trang quản trị, trang đăng ký và trang đăng nhập đều không có thanh cuộn ngang toàn trang.

Ba ảnh chụp dưới đây khớp với giao diện khi chạy lại trên commit đã kiểm tra.

#### Ghi chú của người dùng thường

![Danh sách ghi chú của người dùng thử nghiệm](01-ghi-chu.png)

#### Phản hồi HTTP 403 cho người dùng thường

![Trang từ chối truy cập quản trị](02-tu-choi.png)

#### Trang quản trị

![Danh sách tài khoản, vai trò, số lần đăng nhập sai và trạng thái khóa](03-quan-tri.png)

### Kiểm tra HTTPS

Máy khách HTTP viết bằng Python đã xác minh chứng chỉ thử nghiệm dành cho `127.0.0.1`. Đăng nhập qua HTTPS với token CSRF hợp lệ trả HTTP 303. Cookie phiên có các thuộc tính `Secure`, `HttpOnly` và `SameSite=Lax`. Khi dùng phiên quản trị vừa tạo để truy cập `/admin`, máy chủ trả HTTP 200.

## Giới hạn

- Các ảnh minh họa được chụp bằng Chromium. Phần kiểm tra này không bao gồm Burp Suite.
- Các ca nhập dữ liệu dùng cơ sở dữ liệu mô phỏng theo cấu trúc cũ. Bộ kiểm thử không sử dụng `database.db` cá nhân. Nhật ký Windows chỉ ghi nhận lần chạy pytest.
- Chưa kiểm thử tải, đo chênh lệch thời gian phản hồi hoặc đánh giá triển khai công khai.
