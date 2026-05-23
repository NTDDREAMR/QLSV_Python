# QLSV-Python

## Mục đích
Ứng dụng quản lý sinh viên, giáo viên, lớp học, báo cáo, xuất file Excel, xác thực, gửi mail, v.v.

---

## Cây thư mục & Mô tả

```
QLSV-Python/
│    .env                               # File lưu trữ biến môi trường ẩn (Cấu hình Mail, Database...)
│    .gitignore                         # Chỉ định các file/thư mục Git không được đẩy lên GitHub
│    config.py                          # Lớp cấu hình chính của ứng dụng Flask
│    README.md                          # Tài liệu hướng dẫn và mô tả dự án
│    requirements.txt                   # Danh sách thư viện Python cần thiết để chạy dự án
│    run.py                             # Tệp lệnh khởi chạy ứng dụng (Entry point)
│
├─── app                                # Thư mục mã nguồn chính của ứng dụng
│   │    models.py                      # Định nghĩa các Model database (User, Class, Subject, Score)
│   │    init.py                    # Khởi tạo Flask App, SQLAlchemy, Mail và đăng ký Blueprint
│   │
│   ├─── auth                           # Module quản lý Xác thực & Phân quyền người dùng
│   │        routes.py                  # Xử lý API đăng nhập, đăng xuất, quên mật khẩu
│   │
│   ├─── classes                        # Module quản lý Lớp học
│   │        routes.py                  # Xử lý các nghiệp vụ liên quan đến lớp học
│   │        init.py                # Khởi tạo cấu trúc Blueprint cục bộ của module classes
│   │
│   ├─── reports                        # Module quản lý Báo cáo & Thống kê
│   │        routes.py                  # Xử lý logic xuất tệp tin Excel báo cáo điểm số
│   │        init.py                # Khởi tạo cấu trúc Blueprint cục bộ của module reports
│   │
│   ├─── rules                          # Module thiết lập quy tắc validation và kiểm tra quyền
│   │        permissions.py             # Định nghĩa các Decorator phân quyền (Admin/Teacher/Student)
│   │
│   ├─── students                       # Module quản lý Sinh viên
│   │        routes.py                  # Xử lý hồ sơ, danh sách sinh viên và API thống kê dữ liệu
│   │        init.py                # Khởi tạo cấu trúc Blueprint cục bộ của module students
│   │
│   └─── teachers                       # Module quản lý Giảng viên
│            routes.py                  # Xử lý nghiệp vụ phân lớp, nhập điểm quá trình, cuối kỳ
│            init.py                # Khởi tạo cấu trúc Blueprint cục bộ của module teachers
│
├─── instance                           # Thư mục chứa cơ sở dữ liệu cục bộ
│        students.db                    # File cơ sở dữ liệu SQLite thực tế của dự án
│        students.db-shm                # Tệp bộ nhớ chia sẻ tạm thời của SQLite
│        students.db-wal                # Tệp nhật ký ghi trước (Write-Ahead Log) của SQLite
│
└─── migrations                         # Thư mục quản lý lịch sử cập nhật database (Flask-Migrate)
│        alembic.ini                    # File cấu hình thư viện quản lý phiên bản Alembic
│        env.py                         # File môi trường cấu hình kết nối database để migrate
│        README                         # Hướng dẫn sử dụng thư mục migrations
│        script.py.mako                 # Tệp mẫu để tự động sinh file migration mới
│
└─── versions                       # Thư mục lưu lịch sử các phiên bản database thay đổi
```

---

## Framework, Công nghệ, Thư viện sử dụng

- **Flask**: Web framework chính
- **Flask-SQLAlchemy**: ORM cho database
- **Flask-WTF, WTForms**: Xử lý form, validation
- **Flask-Login**: Quản lý đăng nhập, session
- **Flask-Mail**: Gửi email
- **Flask-Migrate, Alembic**: Migration cho database
- **SQLAlchemy**: ORM core
- **python-dotenv**: Đọc biến môi trường từ file .env
- **pandas**: Xử lý dữ liệu, xuất/nhập file Excel
- **openpyxl**: Đọc/ghi file Excel (.xlsx)
- **itsdangerous, werkzeug**: Bảo mật, session, hash, v.v.

---

## Database

- **SQLite** (file: `instance/students.db`)
  - Đơn giản, dễ triển khai, phù hợp cho ứng dụng nhỏ hoặc demo.
  - Có thể chuyển sang các hệ quản trị khác (MySQL, PostgreSQL) nếu cần.

---

## Hướng dẫn cài đặt

1. **Clone project:**
   ```bash
   git clone <repo-url>
   cd QLSV-Python
   ```
2. **Tạo virtualenv (khuyến nghị):**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   ```
3. **Cài đặt thư viện:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Cấu hình môi trường:**
   - Tạo file `.env` (nếu cần), ví dụ:
     ```env
     FLASK_APP=run.py
     FLASK_ENV=development
     SECRET_KEY=your_secret_key
     SQLALCHEMY_DATABASE_URI=sqlite:///instance/students.db
     MAIL_SERVER=smtp.gmail.com
     MAIL_PORT=587
     MAIL_USE_TLS=1
     MAIL_USERNAME=your_email
     MAIL_PASSWORD=your_password
     ```
5. **Khởi tạo database (nếu chưa có):**
   ```bash
   flask db upgrade
   ```
6. **Chạy ứng dụng:**
   ```bash
   flask run
   ```
   hoặc
   ```bash
   python run.py
   ```

---

## Một số module chính

- **auth**: Đăng nhập, đăng xuất, đổi/quên mật khẩu, xác thực người dùng, tạo tk nhân viên, sinh viên
- **students**: Quản lý sinh viên
- **teachers**: Quản lý giáo viên, chỉnh sửa hồ sơ
- **classes**: Quản lý lớp học, cập nhật điểm, điểm trung bình lớp 
- **reports**: Xuất báo cáo, file Excel
- **rules**: Phân quyền, kiểm soát truy cập

