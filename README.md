# Secure Notes 1.5 · Project 1

Ứng dụng Flask, Jinja2 và SQLite chạy cục bộ. Dùng trình duyệt hiện đại có JavaScript để tạo, sửa, tìm kiếm, ghim và xóa ghi chú. Tìm kiếm chạy trên trình duyệt trong danh sách của tài khoản hiện tại. Nhấn vào nội dung hoặc biểu tượng bút để xem toàn bộ ghi chú.

## Nâng cấp từ GitHub afc7431

Dừng server và sao lưu thư mục cũ. Giải nén bản 1.5 vào thư mục mới, sao chép riêng `.env` và thư mục `instance` từ bản afc7431 sang trước khi chạy. SQLite tự thêm các cột mới khi khởi động, giữ vai trò, tài khoản và ghi chú. Mốc thời gian không có trong dữ liệu cũ được để trống. **Không chọn mục 4 cho bản afc7431.** Bản 1.5 không đọc được dữ liệu mã hóa của V2.

## Demo với dữ liệu thử

1. Tạo admin từ menu và đăng ký một người dùng thường trên web. Đăng nhập người dùng ở hai cửa sổ có kho cookie riêng, ví dụ cửa sổ thường và ẩn danh.
2. Tạo hai ghi chú, ghim một ghi chú, thử tìm kiếm và chỉnh sửa. Tài khoản khác không thấy các ghi chú đó.
3. Vào Tài khoản và đổi mật khẩu. Tải lại cửa sổ còn lại để kiểm tra phiên cũ đã bị thu hồi. Không hỗ trợ quên mật khẩu.
4. Dùng tài khoản thử nhập sai 5 lần để thấy khóa 60 giây. Đăng nhập admin ở cửa sổ khác, chọn Quản trị, mở khóa và lọc nhật ký theo sự kiện mở khóa.

Nhật ký hiển thị tối đa 200 sự kiện gần nhất theo bộ lọc. SQLite giữ lịch sử cho đến khi quản trị hệ thống dọn dữ liệu. Nhật ký lưu thời gian, loại sự kiện, ID tài khoản nếu xác định được và ID đích khi mở khóa. Với lần đăng nhập sai, tên hiển thị là tài khoản được thử, không xác định người thực hiện. Thời gian theo máy chạy Flask.

## Chạy trên Windows

Cài Python 3.12 rồi nhấp đúp `KHOI-DONG.cmd`. Lần đầu cần kết nối Internet để cài thư viện vào `.venv`. Chương trình tự tạo khóa ký nếu chưa có `.env`.

1. Chọn **1** để chạy kiểm thử với dữ liệu tạm.
2. Chọn **2** nếu cần tạo quản trị viên. Dùng tên mới và mật khẩu từ 15 ký tự, tối đa 72 byte UTF-8.
3. Chọn **3** rồi mở [http://127.0.0.1:5000/](http://127.0.0.1:5000/). Đăng ký tài khoản thường trên trang web. Nhấn Ctrl+C để dừng máy chủ.

## Chạy trên macOS hoặc Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python init_env.py
python -m pytest -q
python app.py
```

Để tạo quản trị viên, chạy `python -m flask --app app create-admin` trong môi trường ảo.

## Dữ liệu và cấu hình

- Giữ `.env` và `instance/database.db` khi cập nhật. Không đưa hai tệp này hay khóa riêng lên Git. Biến môi trường `SECRET_KEY` được ưu tiên so với giá trị trong `.env`.
- Chỉ khi cần nhập tài khoản và nội dung từ bản sơ khai chưa có phân quyền, đặt **bản sao** `database.db` đáng tin cậy cạnh `app.py`. Khi cơ sở dữ liệu đích còn trống, chọn **4** hoặc chạy `python -m flask --app app import-legacy database.db`. Tài khoản nhập vào có quyền người dùng thường. Tạo quản trị viên riêng sau khi nhập.
- Để bật HTTPS, đặt cả `TLS_CERT` và `TLS_KEY` trong `.env` trỏ tới chứng chỉ hợp lệ cho `127.0.0.1` và khóa riêng tương ứng. Khởi động lại và truy cập `https://127.0.0.1:5000/`.
- Máy chủ Flask dùng cho thử nghiệm cục bộ. Nội dung ghi chú được lưu dưới dạng văn bản trong SQLite.
