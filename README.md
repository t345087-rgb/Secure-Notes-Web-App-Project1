# Secure Notes – Project 1

Ứng dụng ghi chú cá nhân bằng Flask, SQLite và Jinja2. Bản sửa dựa trên [commit 22412ac](https://github.com/t345087-rgb/Secure-Notes-Web-App-Project1/commit/22412acba230e20c54ad49aabcedb372e1feaa91). Mục đích là chạy thử trên một máy và học cách kiểm chứng từng quy tắc bảo mật.

## 1. Chạy trên Windows

Giải nén toàn bộ vào một thư mục mới. Cài Python 3.12 nếu máy chưa có. Nhấp đúp **KHOI-DONG.cmd**. Lần đầu cần Internet để tải thư viện vào môi trường ảo riêng. Chương trình tự tạo khóa cục bộ nếu chưa có tệp .env.

1. Chọn **1** để kiểm tra bản cài. Kỳ vọng 29 passed. Các bài kiểm thử dùng cơ sở dữ liệu tạm.
2. Nếu muốn giữ ghi chú cũ, làm theo mục 2 rồi chọn **4** trước khi tạo bất kỳ tài khoản nào. Nếu chỉ cần demo mới, bỏ qua bước này.
3. Chọn **2** để tạo quản trị viên, ví dụ tên quantri. Tự đặt mật khẩu ít nhất 15 ký tự, tối đa 72 byte UTF-8. Màn hình không hiện ký tự khi nhập mật khẩu. Gõ lại để xác nhận.
4. Chọn **3** rồi mở [trang chủ](http://127.0.0.1:5000/). Đăng ký một tài khoản thường trên Web. Dùng một cửa sổ riêng tư khác để đăng nhập quản trị viên.
5. Nhấn Ctrl+C trong cửa sổ chạy Flask khi muốn dừng. Những lần sau chỉ cần chọn **3**. Nếu Windows hỏi có dừng tệp lệnh hay không, chọn Y để thoát.

## 2. Tùy chọn nhập ghi chú cũ

Dừng ứng dụng cũ, giữ nguyên thư mục cũ và chép **một bản sao** database.db từ dự án cũ vào cạnh app.py mới. Chọn **4**. Chỉ dùng cơ sở dữ liệu gốc đáng tin cậy của chính bạn. Không chép thẳng vào instance/.

- Nguồn được mở chỉ đọc. Đích là instance/database.db. Nếu đích đã có tài khoản hoặc ghi chú, lệnh dừng và không ghi đè.
- Giữ ID, tên, giá trị băm mật khẩu và quan hệ chủ sở hữu của từng ghi chú. Tất cả tài khoản nhập vào đều trở thành user. Không nhập vai trò admin cũ, phiên, số lần sai hay thời hạn khóa.
- Sau khi nhập, hãy chọn tên **chưa được sử dụng** khi tạo admin mới. Tài khoản cũ vẫn dùng thông tin đăng nhập cũ nếu mật khẩu trong giới hạn 72 byte của bcrypt. Bản này không hỗ trợ tự đặt lại mật khẩu.
- Nếu báo lỗi khi nhập, giữ lại bản sao và xem thông báo. Đừng xóa cơ sở dữ liệu mới để thử lại nếu đã có dữ liệu quan trọng.

## 3. Chạy từng lệnh thay cho menu

Mở PowerShell trong thư mục chứa app.py. Không cần thay chính sách chạy script của Windows.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe init_env.py
.\.venv\Scripts\python.exe -m pytest -q
# Chỉ bỏ dấu # ở lệnh sau khi cần nhập trên DB mới trống
# .\.venv\Scripts\python.exe -m flask --app app import-legacy database.db
.\.venv\Scripts\python.exe -m flask --app app create-admin
.\.venv\Scripts\python.exe app.py
```

Với macOS/Linux, mở terminal trong thư mục cùng cấp app.py.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python init_env.py
python -m pytest -q
# python -m flask --app app import-legacy database.db
python -m flask --app app create-admin
python app.py
```

Nếu dùng môi trường ảo có sẵn, kiểm tra đúng Python 3.12 và cài lại requirements-dev.txt. Khi cổng 5000 bận, dừng tiến trình Flask cũ trước khi chạy lại.

## 4. Cấu hình và bảo mật

- Chạy init_env.py một lần để tạo khóa ký ngẫu nhiên 32 byte. Lệnh không ghi đè .env. Không dùng lại khóa trong commit cũ. Nếu biến SECRET_KEY đã được đặt ngoài ứng dụng, giá trị từ môi trường được ưu tiên. Dùng khóa mới ở mọi nơi từng dùng bản cũ và yêu cầu đăng nhập lại.
- Có thể đổi khóa bằng cách tạo tệp .env mới trong thư mục giải nén sạch bằng init_env.py. Khi đổi khóa trong hệ thống đang dùng, giữ cấu hình TLS nếu có và khởi động lại ứng dụng. Không đưa .env, khóa, cookie hay database lên Git.
- Mặc định ứng dụng nghe HTTP trên 127.0.0.1, chỉ để học và demo cục bộ. Nếu có chứng chỉ hợp lệ cho 127.0.0.1, cấu hình cả TLS_CERT và TLS_KEY trong .env với đường dẫn đến chứng chỉ PEM và khóa riêng tương ứng. Chạy bằng python app.py và mở https://127.0.0.1:5000/. Chế độ này bắt buộc HTTPS và đặt cờ Secure cho cookie. Không bỏ qua cảnh báo chứng chỉ. Gói không kèm khóa hoặc chứng chỉ.
- Chỉ dùng dữ liệu giả khi demo. Bản này dùng máy chủ phát triển Flask, chưa dành cho Internet công cộng. Nội dung ghi chú nằm trong SQLite ở dạng văn bản. Hệ thống giới hạn đăng nhập theo tài khoản, chưa có giới hạn tổng theo nguồn, MFA hay hệ thống khôi phục tài khoản. Chưa đo chênh lệch thời gian phản hồi.
- Các tệp trong docs/ mô tả kết quả kiểm thử trong môi trường phát triển. Hãy chạy lại bộ kiểm thử và ghi nhận kết quả trên máy của bạn trước khi bảo vệ.

## 5. Đọc code theo thứ tự

1. [Các bước sửa và cách tự đối chiếu](docs/CAC-BUOC-SUA.md)
2. [Kết quả và ảnh thực tế từ bản thử nghiệm](docs/KET-QUA.md)
3. [Mã ứng dụng](app.py), [xác thực và phiên](accounts.py), [SQLite](database.py), [giao diện](templates/), [kiểm thử](tests/)

## 6. Đưa thay đổi vào repo hiện có

Tạo nhánh riêng từ bản làm việc đã lưu. Kiểm tra git status trước khi thay tệp. Nếu đã sửa mã sau commit 22412ac, hãy đối chiếu phần thay đổi trước khi chép. Chép nội dung thư mục Secure-Notes vào thư mục Git đang làm, gồm cả .gitignore và .env.example. Không chép .env, instance/, .venv/, database.db, khóa hay chứng chỉ. Giữ nguyên thư mục .git của repo gốc. Xem git diff và git status rồi chạy lại kiểm thử trước khi commit. Không chia sẻ khóa cũ trong báo cáo hoặc ảnh chụp.
