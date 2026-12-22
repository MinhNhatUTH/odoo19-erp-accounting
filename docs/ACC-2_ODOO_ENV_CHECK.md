# ACC-2 — Kiểm tra bản cài Odoo 19.0 thực tế & chốt phạm vi Dependencies

- **Jira Ticket:** `ACC-2` (`EPIC-1: Setup, G0 & Framework`)
- **Môi trường kiểm tra:** Docker Compose (`odoo:19.0` + `postgres:15`)
- **Phiên bản Odoo thực tế:** `Odoo Server 19.0-20261203` (**Community Edition**)

## 1. Kết quả kiểm tra hạ tầng & Addons Path

- **Containers:**
  - `odoo-lab-db-1`: `postgres:15`, port nội bộ `5432`, trạng thái `healthy`.
  - `odoo-lab-web-1`: `odoo:19.0`, bind `127.0.0.1:8069->8069`.
- **Addons paths thực tế khi khởi chạy Odoo:**
  - `/usr/lib/python3/dist-packages/odoo/addons`
  - `/var/lib/odoo/.local/share/Odoo/addons/19.0`
  - `/mnt/extra-addons` *(mount từ `./custom_addons`)*
  - `/usr/lib/python3/dist-packages/addons`
- **Databases hiện có trên PostgreSQL:** `odoo_lab`, `acc_test`.

## 2. Kiểm tra module Accounting có sẵn trên Odoo 19.0 Community

| Module | Có sẵn trong image `odoo:19.0`? | Ghi chú phạm vi |
|---|---|---|
| `base` | Có | Core ORM, `res.users`, `res.groups`, `res.company`, `ir.cron`, `ir.rule`, `ir.model.access`. |
| `account` | Có | Core Invoicing/Journal Entries (`account.move`, `account.move.line`, `account.payment`, `account.bank.statement.line`, `res.company` lock dates). |
| `account_payment` | Có | Tích hợp thanh toán mở rộng (chưa bật làm dependency bắt buộc ở Sprint 0). |
| `account_debit_note` | Có | Hỗ trợ debit note (tham khảo nếu mở rộng sau). |
| `l10n_vn` | Có | Localization Việt Nam (sơ đồ tài khoản/thuế mẫu nếu chọn VAS ở G0). |
| `base_automation` | Có | Automation rules native (không dùng để gọi AI cloud ngoài). |
| `account_accountant` | **Không có** | Thuộc Odoo **Enterprise**; bản Community không có app này. |
| `queue_job` (OCA) | **Không có sẵn** | Không có trong core image; nếu dùng phải cài addon OCA ở Sprint 2 hoặc dùng `ir.cron` + job state model riêng. |

## 3. Đối chiếu Model, Field, State & Security XML ID thực tế trên Odoo 19.0

Các thành phần đã xác minh trực tiếp trong mã nguồn `/usr/lib/python3/dist-packages/odoo/addons/account`:

1. **`account.move` (`models/account_move.py`)**
   - `state`: `'draft'` (Draft), `'posted'` (Posted), `'cancel'` (Cancelled).
   - `move_type`: `'entry'`, `'out_invoice'`, `'out_refund'`, `'in_invoice'`, `'in_refund'`, `'out_receipt'`, `'in_receipt'`.
   - View XML IDs (`views/account_move_views.xml`): `account.view_move_form`, `account.view_move_tree`, `account.view_invoice_tree`, `account.view_move_line_tree`, `account.view_move_line_form`.
2. **`account.payment` (`models/account_payment.py`)**
   - `state`: `'draft'`, `'in_process'`, `'paid'`, `'canceled'`, `'rejected'`.
3. **`account.bank.statement.line` (`models/account_bank_statement_line.py`)**
   - Các field cốt lõi cho đối soát (`ACC-MF-04` & `ACC-AI-01`): `move_id`, `journal_id`, `company_id`, `statement_id`, `payment_ids`, `partner_id`, `payment_ref`, `currency_id`, `amount`, `foreign_currency_id`, `amount_currency`, `amount_residual`, `is_reconciled`, `statement_complete`, `statement_valid`.
4. **Khóa kỳ trên `res.company` (`models/company.py` & `models/account_lock_exception.py`)**
   - Các field khóa kỳ native: `fiscalyear_lock_date`, `tax_lock_date`, `sale_lock_date`, `purchase_lock_date`, `hard_lock_date` (kèm các computed `user_*_lock_date` và model `account.lock.exception`).
5. **Security Groups của `account` (`security/account_security.xml`)**
   - `account.res_groups_privilege_accounting` (`res.groups.privilege`)
   - `account.group_account_invoice` (Invoicing)
   - `account.group_account_basic` (Basic)
   - `account.group_account_readonly` (Show Accounting Features - Readonly)
   - `account.group_account_user` (Accountant)
   - `account.group_account_manager` (Administrator)
   - *Lưu ý từ comment của Odoo 19:* Khi chỉ cài `account` (không có `account_accountant`), phân quyền hiển thị mặc định xoay quanh `group_account_invoice` và `group_account_manager`; cần lưu ý khi phân tách vai trò Kế toán viên / Kế toán trưởng / Kiểm soát viên ở Sprint 2.

## 4. Kết luận chốt Dependencies cho Tuần 1 (Sprint 0)

- **`depends` chính thức trong `__manifest__.py` của `erp_accounting_student`:** `["base", "account"]`.
- **Ranh giới tuyên bố:** Việc cài `account` trên Odoo 19.0 Community cung cấp nền tảng bút toán (`account.move`), dòng bút toán (`account.move.line`), hóa đơn, thanh toán, sao kê ngân hàng và lock dates, **không** đồng nghĩa đủ toàn bộ báo cáo Enterprise (`account_accountant`) hay chuẩn thuế địa phương nếu chưa cấu hình và custom bổ sung theo `REQUIREMENTS.md`.
