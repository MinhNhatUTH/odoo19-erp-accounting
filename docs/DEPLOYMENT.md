# Hướng dẫn triển khai & Kiểm thử (`erp_accounting_student`)

## 1. Yêu cầu môi trường
- Docker Desktop (Docker Engine + Docker Compose v2).
- Image sử dụng: `odoo:19.0` và `postgres:15` (đã khóa trong `compose.yaml`).
- Mạng nội bộ: Web bind về `127.0.0.1:${ODOO_PORT}:8069`; AI model server (khi bật ở Sprint 2–3) chỉ giao tiếp trong internal network của Docker Compose, không gọi API bên thứ ba.

## 2. Khởi tạo cấu hình lần đầu

Từ thư mục gốc `GroupG_Accounting`:

```powershell
Copy-Item .env.example .env
Copy-Item config/odoo.conf.example config/odoo.conf
docker compose up -d
```

Truy cập giao diện Odoo tại `http://127.0.0.1:8069`.

## 3. Cài mới (Install) và Nâng cấp (Upgrade) Module qua CLI

- **Cài mới add-on trên database kiểm thử `erp_acc_test`:**
  ```powershell
  docker compose run --rm web odoo -d erp_acc_test -i erp_accounting_student --stop-after-init
  ```

- **Nâng cấp add-on sau khi sửa code/XML (không dùng uninstall để rollback dữ liệu):**
  ```powershell
  docker compose run --rm web odoo -d erp_acc_test -u erp_accounting_student --stop-after-init
  ```

## 4. Chạy bộ kiểm thử tự động (Unit & Security Tests)

Mọi PR gửi về cho Leader bắt buộc chạy pass toàn bộ test của module:

```powershell
docker compose run --rm web odoo -d erp_acc_test -i erp_accounting_student --test-enable --test-tags /erp_accounting_student --stop-after-init
```

Khi cập nhật trên DB đã cài sẵn:

```powershell
docker compose run --rm web odoo -d erp_acc_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student --stop-after-init
```

## 5. Tạm ngưng tính năng Custom (Feature Toggle)

- Theo yêu cầu đề bài, khi cần tạm ngưng các thao tác mở rộng của `erp_accounting_student`, quản trị viên chỉnh System Parameter `erp_accounting_student.feature_enabled = False` (mặc định `True`).
- Khi tắt cờ này, các action mở rộng của module sẽ chặn thao tác mới có thông báo rõ ràng tại server, **tuyệt đối không gỡ cài đặt (uninstall) module** làm mất dữ liệu lịch sử/audit.
