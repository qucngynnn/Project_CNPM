# Quy trình đóng góp mã nguồn (Git Fork & Pull Request)

Tài liệu này đáp ứng **KAN-20** và quy định bắt buộc của môn học:
> **Chỉ Leader (`thoint1993`) được push/merge/tag trên repository gốc.** Tất cả thành viên làm việc trên **fork** và gửi **Pull Request (PR)**.

## 1. Thiết lập lần đầu (Fork & Clone)

1. Mở repo gốc trên GitHub: `https://github.com/qucngynnn/Project_CNPM`
2. Nhấn **Fork** (góc phải trên) để tạo bản sao về tài khoản GitHub cá nhân.
3. Clone **repo fork của bạn** về máy:
   ```bash
   git clone https://github.com/<ten-github-cua-ban>/Project_CNPM.git
   cd Project_CNPM
   ```
4. Thêm remote `upstream` trỏ về repo gốc để đồng bộ code mới nhất:
   ```bash
   git remote add upstream https://github.com/qucngynnn/Project_CNPM.git
   git remote -v
   ```

## 2. Quy trình làm một task Jira (`KAN-xx`)

1. Đồng bộ nhánh `main` từ `upstream`:
   ```bash
   git checkout main
   git fetch upstream
   git merge upstream/main
   git push origin main
   ```
2. Tạo nhánh mới từ `main` với quy ước tên:
   - Tính năng mới: `feat/KAN-<số>-<mo-ta-ngan>` (ví dụ: `feat/KAN-30-mf02-reserve-delivery`)
   - Sửa lỗi: `fix/KAN-<số>-<mo-ta-ngan>`
   - Tài liệu: `docs/KAN-<số>-<mo-ta-ngan>`
   - Kiểm thử: `test/KAN-<số>-<mo-ta-ngan>`
   ```bash
   git checkout -b feat/KAN-30-mf02-reserve-delivery
   ```
3. Code và kiểm thử trên môi trường Odoo 19 Docker local.
4. Commit theo chuẩn Conventional Commits, kèm mã Jira:
   ```bash
   git add <cac-file-da-sua>
   git commit -m "feat(KAN-30): implement two-step reserve and delivery validation"
   ```
5. Push nhánh lên **fork của bạn** (`origin`):
   ```bash
   git push -u origin feat/KAN-30-mf02-reserve-delivery
   ```
6. Mở **Pull Request** từ nhánh của bạn vào `main` của `qucngynnn/Project_CNPM`:
   - GitHub sẽ tự nạp mẫu [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md).
   - Điền đầy đủ thông tin FR/MF/RQ/AC, diff, kết quả test và checklist.
   - Đợi **Leader** review và merge.

## 3. Quy tắc bảo mật & dữ liệu (Bắt buộc)

**Tuyệt đối KHÔNG commit vào Git:**
- File `.env`, `config/odoo.conf` (chứa mật khẩu DB hoặc `admin_passwd`).
- Dữ liệu backup (`backups/*.zip`, `*.dump`, `*.sql`).
- Mật khẩu, API key, token, thông tin cá nhân (PII) hoặc dữ liệu khách hàng thật.
- Dataset thô dung lượng lớn và trọng số/checkpoint AI lớn (chỉ commit manifest, checksum và hướng dẫn tải/tái tạo).

## 4. Checklist nhanh cho thành viên mới (Nghiệm thu KAN-20)

- [ ] Đã fork repo `qucngynnn/Project_CNPM` về tài khoản cá nhân.
- [ ] Đã thêm remote `upstream`.
- [ ] Đã tạo nhánh thử nghiệm và gửi ít nhất **1 Pull Request** thành công (ví dụ cập nhật tên mình hoặc thêm ghi chú docs).
- [ ] Leader đã review và xác nhận PR hợp lệ.
