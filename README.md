# Project CNPM — Odoo 19 Inventory ERP

Dự án môn **Công nghệ phần mềm (UTH)** — Phân hệ **Inventory (Kho)** trên nền tảng **Odoo 19.0 Community + PostgreSQL 16** (Docker self-hosted).

- **Add-on custom của nhóm:** `erp_inventory_student` (nằm trong `custom_addons/`, phụ thuộc `base`, `stock`).
- **Quản lý tiến độ:** Jira `Team_VHVL_CNPM` (`KAN`).
- **Quy trình Git:** Thành viên làm việc trên **fork** và gửi **Pull Request** về repo gốc. **Chỉ Leader merge/push/tag trên nhánh `main`.** Xem chi tiết tại [CONTRIBUTING.md](CONTRIBUTING.md).

## 1. Cấu trúc repository

```text
Project_CNPM/
├── .github/
│   └── PULL_REQUEST_TEMPLATE.md   # Mẫu Pull Request bắt buộc theo đề bài
├── config/
│   └── odoo.conf.example          # Mẫu cấu hình Odoo 19 (copy thành odoo.conf)
├── custom_addons/                 # Nơi đặt custom add-on erp_inventory_student
├── docs/
│   └── SETUP_ODOO19.md            # Hướng dẫn cài đặt Odoo 19 & PostgreSQL (KAN-23 / KAN-53)
├── backups/                       # Thư mục backup local (đã gitignore)
├── .env.example                   # Mẫu biến môi trường Docker Compose
├── .gitignore
├── compose.yaml                   # Docker Compose cho Odoo 19.0 + PostgreSQL 16
├── CONTRIBUTING.md                # Quy trình Fork / Branch / PR (KAN-20)
└── README.md
```

## 2. Bắt đầu nhanh (Quick Start)

1. Mở **Docker Desktop** (Windows WSL 2 hoặc macOS).
2. Tạo file cấu hình local từ file mẫu:
   - Copy `.env.example` → `.env` và đặt `ODOO_DB_PASSWORD`.
   - Copy `config/odoo.conf.example` → `config/odoo.conf` và đặt `admin_passwd` (khác mật khẩu DB).
3. Khởi động stack:
   ```bash
   docker compose up -d
   ```
4. Truy cập http://127.0.0.1:8069, tạo database `odoo_lab`, vào **Apps** và cài module **Inventory** (`stock`).

👉 Xem hướng dẫn chi tiết, cách kiểm tra và xử lý lỗi tại [docs/SETUP_ODOO19.md](docs/SETUP_ODOO19.md).

## 3. Phạm vi 7 Main Flows bắt buộc

| Mã | Tên luồng | Mô tả ngắn |
| --- | --- | --- |
| `WHS-MF-01` | Nhận hàng vào kho | Kiểm nhận, lô/serial, chống xác nhận trùng |
| `WHS-MF-02` | Đặt giữ & xuất hàng | Tách bước giữ/xuất, chống oversell khi đồng thời |
| `WHS-MF-03` | Chuyển hàng nội bộ | Theo dõi nguồn → đang chuyển (`in-transit`) → đích |
| `WHS-MF-04` | Kiểm kê & điều chỉnh tồn | Cutoff snapshot, duyệt chênh lệch, không sửa raw SQL |
| `WHS-MF-05` | Truy vết lô & hàng trả | Lịch sử lô/serial, cách ly hàng lỗi/hết hạn |
| `WHS-MF-06` | **AI-01:** Dự báo nhu cầu | Global forecaster đa SKU/kho (`p10/p50/p90`, 4/8/12 tuần) |
| `WHS-MF-07` | **AI-02:** Phát hiện bất thường | Anomaly detection luân chuyển/điều chỉnh tồn |

> **Lưu ý:** Toàn bộ model AI chạy **nội bộ (local-only)**, cấm gọi API bên thứ ba (`LOCAL-01..03`). Không sửa `stock.quant` bằng raw SQL.
