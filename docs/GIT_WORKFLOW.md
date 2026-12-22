# Quy trình Git, Nhánh, Bảo vệ nhánh & Fork/PR (ACC-1)

Tài liệu này quy định quy trình làm việc trên GitHub cho dự án **ERP Accounting Student - Group G** (`https://github.com/minhnhatuth/odoo19-erp-accounting`), đồng bộ với Jira project key `ACC`.

## 1. Cấu trúc nhánh (Branching Strategy)

- `main`: Nhánh ổn định, phản ánh trạng thái đã được Leader review và đạt kiểm thử của từng Sprint.
- `dev`: Nhánh tích hợp nội bộ trước khi tổng hợp PR lên `main` (hoặc dùng trực tiếp qua PR từ fork/nhánh tính năng).
- Nhánh công việc: đặt tên theo mã task Jira:
  - `ACC-<số>-<mô-tả-ngắn>` (ví dụ: `ACC-1-git-setup`, `ACC-3-g0-policy-scope`, `ACC-4-skeleton-module`).

## 2. Quy tắc bảo vệ nhánh (Branch Protection Rules)

Cấu hình bảo vệ trên nhánh `main` (GitHub Settings -> Branches -> Branch protection rules):
1. **Require a pull request before merging**: bắt buộc mở PR, tối thiểu **1 approval** (Leader review & merge).
2. **Dismiss stale pull request approvals when new commits are pushed**: bật để đảm bảo commit mới phải được review lại.
3. **Require status checks to pass before merging**: yêu cầu kiểm tra cài đặt/test module `erp_accounting_student` đạt trước khi merge.
4. **Do not allow bypassing / Restrict direct pushes & force-push**: không đẩy trực tiếp lên `main`, không `git push --force` lên `main`.

## 3. Quy trình Fork & Pull Request cho thành viên

1. **Fork repository gốc** về tài khoản GitHub cá nhân (hoặc tạo nhánh từ repo nếu được cấp quyền nhánh tính năng).
2. Clone fork về máy và thêm `upstream`:
   ```bash
   git clone https://github.com/<username>/odoo19-erp-accounting.git
   cd odoo19-erp-accounting
   git remote add upstream https://github.com/minhnhatuth/odoo19-erp-accounting.git
   ```
3. Đồng bộ trước khi làm task mới:
   ```bash
   git fetch upstream
   git checkout main
   git pull upstream main
   git checkout -b ACC-<n>-mo-ta-ngan
   ```
4. Code/viết tài liệu theo phạm vi của `ACC-<n>`, không sửa file ngoài phạm vi task, không commit `.env`, `config/odoo.conf`, filestore hay log.
5. Format commit message:
   ```text
   ACC-<n>: <mô tả ngắn gọn việc đã làm>
   ```
6. Chạy test trên Docker Odoo 19.0 trước khi push:
   ```bash
   docker exec odoo-lab-web-1 odoo --stop-after-init --http-port=8071 -d acc_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student
   ```
7. Push nhánh lên fork cá nhân và mở **Pull Request** về `main` (hoặc `dev`) theo `.github/PULL_REQUEST_TEMPLATE.md`.
8. **Chỉ Leader** thực hiện merge PR sau khi đối chiếu checklist DoD và trạng thái Jira.
