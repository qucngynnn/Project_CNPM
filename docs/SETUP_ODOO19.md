# Hướng dẫn cài đặt Odoo 19.0 & PostgreSQL 16 bằng Docker

Tài liệu này phục vụ **KAN-23** & **KAN-53**: đảm bảo mọi thành viên trong nhóm dựng lại được môi trường giống hệt nhau và chạy được module **Inventory (`stock`)**.

## 1. Yêu cầu môi trường

- **Docker Desktop** (Windows 10/11 với backend **WSL 2**, hoặc macOS Apple Silicon/Intel).
- **Git**.
- **RAM trống:** tối thiểu ~4–6 GB cho Docker; **đĩa trống:** 15–25 GB.

Kiểm tra Docker trước khi bắt đầu:

```bash
docker version
docker compose version
```

> Lưu ý: Mở **Docker Desktop** và đợi trạng thái engine báo *Running* trước khi chạy lệnh.

## 2. Tạo file cấu hình local (không commit)

### Windows PowerShell

```powershell
Copy-Item .env.example .env
Copy-Item config\odoo.conf.example config\odoo.conf
```

### macOS / Linux / WSL

```bash
cp .env.example .env
cp config/odoo.conf.example config/odoo.conf
```

Mở `.env` và `config/odoo.conf` để thay mật khẩu:
- Trong `.env`: đổi `ODOO_DB_PASSWORD` thành chuỗi ngẫu nhiên (chữ + số).
- Trong `config/odoo.conf`: đổi `admin_passwd` thành **một mật khẩu khác** (đây là Master Password để tạo/quản lý database trên web).

## 3. Khởi động Odoo 19 + PostgreSQL 16

Từ thư mục gốc `Project_CNPM/`:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

Chờ hai service `db` (`healthy`) và `web` (`running`). Xem log nếu cần:

```bash
docker compose logs --tail=50 db
docker compose logs --tail=100 web
```

Kiểm tra sâu bên trong container:

```bash
docker compose exec web odoo --version
docker compose exec web ls -la /mnt/extra-addons
docker compose exec db pg_isready -U odoo -d postgres
```

## 4. Tạo database & cài module Inventory (`stock`)

1. Mở trình duyệt: http://127.0.0.1:8069 (hoặc http://localhost:8069).
2. Điền thông tin tạo database mới:
   - **Master Password:** giá trị `admin_passwd` trong `config/odoo.conf`.
   - **Database Name:** `odoo_lab`
   - **Email:** `admin@example.test` (tài khoản lab)
   - **Password:** mật khẩu đăng nhập admin ERP (đặt riêng, khác mật khẩu DB và Master Password).
   - **Language:** English (hoặc Vietnamese nếu muốn).
   - **Country:** Vietnam.
   - **Demo Data:** có thể bỏ chọn để giữ DB sạch.
3. Đăng nhập vào Odoo → mở **Apps** → tìm **Inventory** (`stock`) → bấm **Activate / Install**.
4. Sau khi cài xong, mở **App Launcher** kiểm tra biểu tượng **Inventory** xuất hiện và vào được **Operations** (Receipts / Deliveries / Internal Transfers).

## 5. Các thao tác thường dùng

| Thao tác | Lệnh |
| --- | --- |
| Dừng container (giữ dữ liệu) | `docker compose stop` |
| Chạy lại container | `docker compose start` |
| Restart Odoo để nạp Python mới | `docker compose restart web` |
| Xem log trực tiếp | `docker compose logs -f web` |
| Tắt & xóa container (vẫn giữ volume DB) | `docker compose down` |

> **Cảnh báo:** Không chạy `docker compose down -v` nếu không muốn **xóa toàn bộ database và dữ liệu Odoo**.

## 6. Xử lý lỗi thường gặp

- **`Cannot connect to Docker daemon` / pipe not found:** Mở ứng dụng **Docker Desktop** và chờ engine khởi động xong.
- **Cổng `8069` bị chiếm:** Đổi `ODOO_HTTP_PORT=8070` trong file `.env`, rồi chạy `docker compose up -d`.
- **Lỗi `Permission denied` khi bind mount trên Windows/WSL:** Kiểm tra quyền chia sẻ ổ đĩa trong Docker Desktop → Settings → Resources.
- **Không thấy custom addon sau khi thêm file:** Restart web (`docker compose restart web`), bật Developer Mode (`/web?debug=1`), vào **Apps → Update Apps List**.

## 7. Checklist cho thành viên cài thử (`KAN-53`)

- [ ] Clone repo về máy mới và tạo `.env` + `config/odoo.conf`.
- [ ] Chạy `docker compose up -d` thành công (`db` healthy, `web` running).
- [ ] Tạo database `odoo_lab` và cài được module **Inventory (`stock`)**.
- [ ] Restart container (`docker compose restart web`) mà dữ liệu vẫn còn nguyên.
- [ ] Xác nhận / comment kết quả vào task `KAN-53` trên Jira.
