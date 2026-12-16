# Kết quả kiểm tra bản sửa

Ngày kiểm tra 15/12/2026. Chạy trên Linux, Python 3.12.16, Flask 3.1.3. Dùng các tài khoản và ghi chú giả, cơ sở dữ liệu tạm. Mã gốc tham chiếu là 22412ac. Đây là kết quả của bản sửa đi kèm, không áp dụng cho mã gốc.

## Kiểm thử tự động

| Tệp | Số ca đạt | Phạm vi |
|---|---:|---|
| tests/test_roles.py | 6 | Quyền đăng ký, CLI admin, thu hồi quyền, thu hồi phiên, hết hạn, đổi khóa |
| tests/test_notes.py | 7 | Quyền chủ sở hữu, escape HTML, GET, CSRF, khách, giới hạn dữ liệu |
| tests/test_auth.py | 7 | Mốc khóa, thông báo, tên trùng, mật khẩu UTF-8, salt, truy vấn, bộ đếm theo tài khoản |
| tests/test_config.py | 6 | Khởi tạo khóa, cấu hình, HTTP/HTTPS, nhập dữ liệu cũ, hoàn tác khi nhập lỗi |
| **Tổng** | **26** | **Không bỏ qua ca nào** |

Nhật ký đầy đủ nằm trong [pytest.txt](pytest.txt). Các test dùng bcrypt cost 4 để giảm thời gian chạy. CSRF vẫn bật. Thử nghiệm giao diện dùng cấu hình thực tế của ứng dụng với bcrypt cost 12.

## Kiểm tra trên Chromium

Chạy ứng dụng bằng python app.py trên 127.0.0.1 trong thư mục tạm. Tạo quản trị viên bằng CLI. Chromium 158.0.8127.0 đã đăng ký người dùng, đăng nhập, lưu hai ghi chú, kiểm tra phản hồi 403, xóa một ghi chú, đăng xuất và đăng nhập với quyền quản trị. Kiểm tra bổ sung chiều rộng 390 px cho trang chủ, quản trị, đăng ký và đăng nhập. Không có cuộn ngang toàn trang trong các màn hình đã thử.

### Ghi chú trong phiên người dùng thường

![Danh sách ghi chú của người dùng thử nghiệm](01-ghi-chu.png)

### Phản hồi 403 cho tài khoản thường

![Trang từ chối truy cập quản trị](02-tu-choi.png)

### Trang quản trị không chứa giá trị băm mật khẩu

![Trang quản trị có tên tài khoản, vai trò, số lần sai và trạng thái](03-quan-tri.png)

## Kiểm tra HTTPS

Dùng chứng chỉ thử nghiệm tạm có địa chỉ 127.0.0.1 và một HTTP client của Python xác minh chứng chỉ. Đăng nhập HTTPS với token hợp lệ trả 303. Cookie có Secure, HttpOnly và SameSite=Lax. Phiên đăng nhập nhận 200 ở trang quản trị. Không phân phối khóa hay chứng chỉ thử nghiệm.

## Giới hạn

- Các ảnh trên do Chromium ghi lại trong lần chạy thử này, không phải ảnh Burp Suite của sinh viên.
- Bài kiểm thử nhập dữ liệu dùng cơ sở dữ liệu mô phỏng theo cấu trúc cũ. Chưa kiểm tra trên database.db cá nhân hay chạy trực tiếp menu .cmd trên Windows.
- Chưa kiểm thử tải, đo kênh thời gian hoặc đánh giá triển khai công khai. Kết quả chỉ áp dụng cho các trường hợp đã thử.
