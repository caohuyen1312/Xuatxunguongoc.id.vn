# XuatXu — Mỹ phẩm hồng pastel

Website Flask tiếng Việt, giữ bố cục và chức năng của bản XuatXu: danh mục, tra cứu, QR, xem nhanh, nguồn và bằng chứng, hỏi đáp, mô phỏng chuỗi băm, trải nghiệm 6 bước và góp ý.

## Đưa lên GitHub

1. Giải nén ZIP này.
2. Tạo repository GitHub, chọn **Add file → Upload files**.
3. Tải toàn bộ file và các thư mục trong bản giải nén lên repository. `app.py`, `requirements.txt`, `render.yaml`, `data/`, `templates/` và `static/` phải ở thư mục gốc của repository.
4. Chọn **Commit changes**. Đừng chỉ tải mỗi file ZIP lên nếu muốn kết nối với dịch vụ triển khai.

Đây là ứng dụng Python có backend; GitHub lưu mã nguồn. GitHub Pages không chạy backend Flask. Có thể kết nối repository với Render Web Service hoặc máy chủ hỗ trợ Python.

## Chạy trên máy Windows

Mở PowerShell trong thư mục chứa `app.py`:

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

Mở http://127.0.0.1:5057/. Không cần khóa API để dùng bản mẫu.

## Triển khai Render

Trong Render chọn **New → Web Service**, kết nối repository GitHub:

- Language: Python 3.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
- Health check path: `/api/health`
- Root Directory: để trống nếu `app.py` ở gốc repository.

Cũng có thể dùng cấu hình Blueprint `render.yaml` đi kèm. Chọn gói dịch vụ phù hợp trong tài khoản của bạn; bản ZIP không tự tạo dịch vụ hay phát sinh đăng ký.

Ứng dụng tự nhận `RENDER_EXTERNAL_URL` để QR trỏ đúng trang Render. Nếu đã cấu hình tên miền riêng, đặt biến môi trường `PUBLIC_BASE_URL` bằng URL HTTPS của website, ví dụ `https://tenmiencuaban.com`, rồi triển khai lại. Khi chạy cục bộ mà chưa cấu hình biến này, QR mặc định trỏ về `https://caohuyen.work.gd`.

Tài liệu chính thức: [Triển khai Flask](https://render.com/docs/deploy-flask), [biến môi trường Render](https://render.com/docs/environment-variables).

## Dữ liệu và sửa nội dung

- `data/init.json`: 9 sản phẩm, 108 câu hỏi, kho tri thức và danh sách nguồn.
- `data/profiles/*.json`: hồ sơ chi tiết từng sản phẩm. Giữ đồng bộ thông tin sản phẩm, câu trả lời và nguồn với `init.json`.
- `data/tech-demo.json`: chuỗi SHA-256 mô phỏng. Nếu thay payload phải tính lại các hash liên kết; chức năng kiểm tra sẽ báo lỗi nếu không khớp.
- `static/documents/`: 36 tài liệu bằng chứng minh họa cùng trang giới thiệu phạm vi dữ liệu.
- `static/images/`: ảnh bìa, bao bì SVG và favicon.
- `static/cosmetics.css`: màu hồng pastel và các điều chỉnh hiển thị.
- `static/style.css`, `templates/index.html`: giao diện và JavaScript.
- `app.py`: API, QR, trả lời mô phỏng, kiểm tra chuỗi băm và lưu góp ý.

Sau khi sửa JSON, khởi động lại ứng dụng hoặc deploy lại để nạp dữ liệu mới. Gói này chạy độc lập, không cần thư mục dự án cũ hay công cụ tạo dữ liệu bên ngoài.

## Kiểm tra

```powershell
.\.venv\Scripts\python check_backend.py
.\.venv\Scripts\python check_cosmetics.py
```

Giao diện nguồn đã được kiểm tra ở 320, 390, 768, 1024 và 1440 px; tra cứu, 9 QR, 36 tài liệu, hỏi đáp theo sản phẩm, mô phỏng sửa/khôi phục hash và trình diễn 6 bước.

## Phạm vi bản mẫu

Toàn bộ sản phẩm NORI LAB, thương hiệu, giá, xuất xứ, doanh nghiệp, lô hàng, tài liệu và hành trình là giả định. Không đại diện cho hàng hóa đang bán hoặc chứng nhận thực tế. Trợ lý sử dụng câu trả lời mô phỏng có nguồn, chưa kết nối mô hình AI thật. Chuỗi băm là minh họa kỹ thuật, không phải blockchain thật và không tự chứng minh dữ liệu đầu vào đúng.

Góp ý được lưu trong `instance/feedback.sqlite3`, không được công khai qua API. Để giữ góp ý qua các lần triển khai trên dịch vụ có hệ thống file tạm thời, cần cấu hình ổ lưu trữ bền vững và đặt `FEEDBACK_DB` đến file trên ổ đó. Gói không chứa góp ý cá nhân, khóa SSH, API key, môi trường Python hoặc cấu hình VPS riêng.
