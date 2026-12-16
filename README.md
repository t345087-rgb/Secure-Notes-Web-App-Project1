# Secure Notes

Ứng dụng ghi chú cá nhân chạy trên máy cục bộ với Flask, Jinja2 và SQLite. Người dùng đăng ký, đăng nhập, thêm và xóa ghi chú của mình. Quản trị viên có thể xem trạng thái tài khoản.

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
- Nếu cần nhập dữ liệu từ phiên bản cũ, đặt **bản sao** `database.db` đáng tin cậy cạnh `app.py`. Khi cơ sở dữ liệu đích còn trống, chọn **4** hoặc chạy `python -m flask --app app import-legacy database.db`. Tài khoản nhập vào có quyền người dùng thường. Tạo quản trị viên riêng sau khi nhập.
- Để bật HTTPS, đặt cả `TLS_CERT` và `TLS_KEY` trong `.env` trỏ tới chứng chỉ hợp lệ cho `127.0.0.1` và khóa riêng tương ứng. Khởi động lại và truy cập `https://127.0.0.1:5000/`.
- Máy chủ Flask dùng cho thử nghiệm cục bộ. Nội dung ghi chú được lưu dưới dạng văn bản trong SQLite.
