# ACC-3 & ACC-5: Thiết kế Kiến trúc & Khai báo Kỹ thuật trước Code (SWD)

Tài liệu này khai báo đầy đủ các thành phần bắt buộc tại **Mục 3 `CUSTOMIZATION.md`** để 5 thành viên (1 Leader + 4 TV) lập trình thống nhất, đúng chuẩn Odoo 19.0 và không xung đột file.

---

## 1. Điểm Kế thừa Native & External XML ID đã xác minh trên Odoo 19.0

- **Dependencies public:** `['base', 'account']`.
- **Models Native mở rộng bằng `_inherit`:**
  - `account.move` (`addons/account/models/account_move.py`): Mở rộng quy trình duyệt, khóa phiên bản `version_no`, khóa chống trùng `(company_id, business_key, source_version)` và kiểm soát quyền ở `action_post`, `button_draft`, `write`, `unlink`.
  - `account.payment` (`addons/account/models/account_payment.py`): Mở rộng kiểm soát duyệt chi, bằng chứng chi (`payment_proof_ref`) và chống phân bổ vượt `amount_residual` ở `ACC-13`.
  - `account.bank.statement.line` (`addons/account/models/account_bank_statement_line.py`): Mở rộng trạng thái đối soát chi tiết ở Sprint 2 (`ACC-MF-04`).
- **Views Native kế thừa (đã đối chiếu `addons/account/views/account_move_views.xml` nhánh `19.0`):**
  - `account.view_move_form`:
    - Chèn các nút `Gửi duyệt` (`action_submit_approval`), `Duyệt & Ghi sổ` (`action_approve_and_post`), `Từ chối` (`action_reject_approval`) và badge `approval_state` vào `//header`.
    - Chèn tab `Kiểm soát & Truy vết (ERP Student)` vào `//sheet/notebook` hiển thị `approval_state`, `version_no`, `business_key`, `source_version`, `submitted_by_id`, `approved_by_id`, `reject_reason`, `origin_move_id`.
- **Nhóm quyền Native tham chiếu (`addons/account/security/account_security.xml` nhánh `19.0`):**
  - `base.module_category_accounting`
  - `account.group_account_readonly`
  - `account.group_account_user`
  - `account.group_account_manager`

---

## 2. Khai báo Schema Model Nền tảng (`ACC-10` — Đã hiện thực) & Model Mở rộng

### 2.1. Mở rộng `account.move` (`models/account_move_base.py` — Leader `ACC-10`)
| Tên trường | Kiểu dữ liệu | Thuộc tính / Ràng buộc | Mục đích truy vết |
| --- | --- | --- | --- |
| `approval_state` | `Selection` | `draft` / `pending` / `approved` / `rejected` (default `'draft'`, `copy=False`, `index=True`) | Tách trạng thái duyệt khỏi `state` core của Odoo |
| `version_no` | `Integer` | `default=1`, `copy=False`, `readonly=True`, `required=True` | Khóa phiên bản chống ghi đè/duyệt đồng thời |
| `business_key` | `Char` | `copy=False`, `index=True` | Mã định danh nghiệp vụ/sự kiện liên phân hệ |
| `source_version` | `Integer` | `default=1`, `copy=False` | Phiên bản chứng từ nguồn đi kèm `business_key` |
| `submitted_by_id` | `Many2one('res.users')` | `copy=False`, `readonly=True` | Người gửi duyệt (kiểm tra tách người lập – người duyệt) |
| `submitted_at` | `Datetime` | `copy=False`, `readonly=True` | Thời điểm gửi duyệt |
| `approved_by_id` | `Many2one('res.users')` | `copy=False`, `readonly=True` | Kế toán trưởng duyệt |
| `approved_at` | `Datetime` | `copy=False`, `readonly=True` | Thời điểm duyệt |
| `reject_reason` | `Text` | `copy=False` | Lý do từ chối duyệt |
| `origin_move_id` | `Many2one('account.move')` | `copy=False`, `index=True` | Liên kết về bút toán gốc khi lập bút toán điều chỉnh |

- **Ràng buộc CSDL (`models.Constraint` chuẩn Odoo 19.0):**
  - `_unique_company_business_key_version`: `UNIQUE(company_id, business_key, source_version)` đảm bảo idempotency cấp PostgreSQL (PostgreSQL cho phép nhiều dòng `business_key IS NULL`, nhưng chặn tuyệt đối mọi bản ghi trùng khi `business_key` được cấp giá trị).
  - `_positive_version_no`: `CHECK(version_no >= 1)`.

### 2.2. Nhật ký kiểm toán bất biến `erp.accounting.audit.log` (`models/audit_log.py` — Leader `ACC-10`)
- Lưu vết mọi thao tác nhạy cảm: gửi duyệt, duyệt ghi sổ, từ chối, mở khóa/khóa kỳ, duyệt đề nghị AI.
- Trường chính: `company_id`, `res_model`, `res_id`, `action`, `actor_id`, `prev_state`, `new_state`, `version_no`, `reason`, `create_date`.
- Bất biến ở server: chặn hoàn toàn `write()` và `unlink()` đối với mọi user (kể cả quản trị viên); ACL chỉ mở `perm_read=1`, `perm_create/write/unlink=0` cho user đọc và tạo log qua hàm nội bộ có kiểm tra quyền nghiệp vụ trước đó.

### 2.3. Hợp đồng Model AI & Tác vụ nền (Dành cho Sprint 2–3)
- **`erp.accounting.ai.run`:** Quản lý job chạy nền qua bảng hàng đợi transactional + `ir.cron` worker sử dụng `SELECT ... FOR UPDATE SKIP LOCKED`:
  - Trường bắt buộc: `name` (tracking code), `task_type` (`ai_01_recon` / `ai_02_cashflow`), `company_id`, `owner_id`, `res_model`, `res_id`, `expected_source_version`, `idempotency_key`, `input_snapshot_json` (bất biến), `input_checksum`, `model_version`, `state` (`queued`, `running`, `done`, `failed`, `expired`), `retry_count`, `max_retries`, `error_code`, `error_message`.
  - **Bảo đảm Transaction:** Bản ghi snapshot & job tạo chung transaction với request của user (nếu transaction rollback thì job tự động rollback, không sinh job mồ côi).
- **`erp.accounting.ai.proposal`:**
  - Trường bắt buộc: `run_id`, `task_type`, `company_id`, `owner_id`, `res_model`, `res_id`, `source_version`, `model_version`, `cutoff_date`, `confidence_score`, `uncertainty_json`, `payload_json` (Top-3 nhóm `ledger_ids` hoặc bảng forecast `p10/p50/p90` 4/8/12 tuần), `explanation_text`, `state` (`proposed`, `abstained`, `accepted`, `rejected`, `expired`), `reviewed_by_id`, `reviewed_at`, `review_reason`.

---

## 3. Phân vùng File Chống Xung đột cho Nhóm 5 Người (Sprint 1)

Để 4 thành viên code song song trên nhánh riêng mà không đụng merge conflict với nhau:

| Mã Jira | Phụ trách | File được phép tạo / chỉnh sửa riêng | Hook sử dụng từ `ACC-10` |
| --- | --- | --- | --- |
| **`ACC-10`** | **Leader** | `models/account_move_base.py`, `models/audit_log.py`, `security/groups.xml`, `security/ir.model.access.csv`, `security/rules.xml`, `views/student_views.xml`, `tests/test_acc10_security_version.py` | Cung cấp 3 nhóm quyền, `version_no`, `_check_expected_version()`, `_check_feature_enabled()`, `_log_accounting_audit()` |
| **`ACC-11`** | **TV 1 (MF-01)** | `models/account_move_mf01_manual.py`, `tests/test_acc11_mf01_manual_entry.py` | Override/extend `_validate_manual_entry_balance_and_period()` được gọi tự động trong `action_submit_approval` & `action_approve_and_post` |
| **`ACC-12`** | **TV 2 (MF-02)** | `models/account_move_mf02_invoice.py`, `tests/test_acc12_mf02_invoice_idempotency.py` | Dùng `business_key`, `source_version` + viết hàm `create_or_get_invoice_receivable_payable()` chống trùng sự kiện 2–3 lần |
| **`ACC-13`** | **TV 3 (MF-03)** | `models/account_payment_mf03_vendor.py`, `views/payment_mf03_views.xml`, `tests/test_acc13_mf03_vendor_payment.py` | Dùng `group_accountant_staff` / `group_chief_accountant`, hạn mức `approval_threshold` và `_log_accounting_audit()` |
| **`ACC-14`** | **TV 4 (AI-01)** | `ai_pipeline/acc_ai_01/` (`schema.py`, `split.py`, `baseline_rule.py`, `baseline_linear.py`, `tests/test_split_no_leakage.py`) | Độc lập hoàn toàn với thư mục `models/`, bám sát schema mục 3.1 `docs/G0.md` |
