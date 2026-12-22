# DEPLOYMENT — Hướng dẫn triển khai, nâng cấp & sao lưu

## 1. Khởi tạo môi trường từ checkout sạch

1. Copy `.env.example` -> `.env`, đặt `ODOO_DB_PASSWORD`.
2. Copy `config/odoo.conf.example` -> `config/odoo.conf`, đặt `admin_passwd` (khác mật khẩu DB).
3. Khởi động stack:
   ```bash
   docker compose up -d
   docker compose ps
   ```
4. Truy cập `http://127.0.0.1:8069` để quản lý database (`odoo_lab` hoặc `acc_test`), **không** chọn Demo Data cho database chính.

## 2. Cài đặt / Nâng cấp & Test module `erp_accounting_student`

- Cài mới trên database test:
  ```bash
  docker exec odoo-lab-web-1 odoo --stop-after-init --http-port=8071 -d acc_test -i erp_accounting_student --test-enable --test-tags /erp_accounting_student
  ```
- Nâng cấp khi sửa code/XML:
  ```bash
  docker exec odoo-lab-web-1 odoo --stop-after-init --http-port=8071 -d acc_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student
  ```

## 3. Lưu ý giữ dữ liệu & Backup

- **Tuyệt đối không** chạy `docker compose down -v` nếu muốn giữ `db_data` và `odoo_data`.
- Backup PostgreSQL nhanh:
  ```bash
  docker exec odoo-lab-db-1 pg_dump -U odoo -Fc acc_test > backups/acc_test.dump
  ```
- Không dùng uninstall module để ẩn tính năng hay rollback dữ liệu nghiệp vụ.
