# ACC-5 — Bản khai báo trước code (Pre-Code Specification)

- **Jira Ticket:** `ACC-5` (`EPIC-1: Setup, G0 & Framework`)
- **Module:** `erp_accounting_student` (Odoo 19.0 Community, `depends: ["base", "account"]`)
- **Căn cứ:** `REQUIREMENTS.md`, `CUSTOMIZATION.md`, `docs/ACC-2_ODOO_ENV_CHECK.md`, `docs/G0.md`

> Tài liệu này là **bản khai báo trước code** cho Sprint 0 (Tuần 1), đối chiếu ánh xạ giữa yêu cầu nghiệp vụ (`ACC-FR/MF/RQ/AC`) và kiến trúc Odoo 19.0 trước khi triển khai code chi tiết ở Sprint 2–4.

## 1. Truy vết Yêu cầu -> Native Odoo 19.0 -> Custom dự kiến

| Luồng / Mã RQ | Model Native Odoo 19.0 (đã kiểm chứng) | Phần Native tái sử dụng | Phần Custom dự kiến (`erp_accounting_student` ở Sprint 2+) |
|---|---|---|---|
| `ACC-MF-01` / `ACC-FR-01` / `ACC-RQ-CORE-01` | `account.move`, `account.move.line` | `state` (`draft`/`posted`/`cancel`), `move_type='entry'`, `action_post()`, `line_ids` (`debit`, `credit`, `currency_id`). | Trạng thái review/trình duyệt riêng (`x_review_state`), maker-checker constraint, kiểm tra cân đối theo tolerance & `version` check khi duyệt ghi sổ. **Không** ghi đè `state` core bằng bảng song song. |
| `ACC-MF-02` / `ACC-FR-02` / `ACC-RQ-CORE-02` | `account.move` (`out_invoice`, `in_invoice`, `out_refund`, `in_refund`) | Hóa đơn native, dòng thuế, đối tác `partner_id`, tham chiếu `ref`. | Khóa idempotency `(source_model, source_id, source_version)` cho sự kiện ghi nhận công nợ từ phân hệ khác; nhận lại sự kiện trả mã bút toán cũ, không nhân đôi. |
| `ACC-MF-03` / `ACC-FR-03` / `ACC-RQ-CORE-03` | `account.payment`, `account.move.line` | `account.payment` (`state`: `draft`/`in_process`/`paid`/`canceled`/`rejected`), `reconcile()`. | Quy trình duyệt chi theo hạn mức (`res.company`), chứng từ bằng chứng chi, khóa chống phân bổ trùng và kiểm tra không vượt số dư mở. |
| `ACC-MF-04` / `ACC-FR-04` / `ACC-RQ-CORE-04` | `account.bank.statement.line`, `account.move.line` | `payment_ref`, `amount`, `amount_residual`, `currency_id`, `is_reconciled`, `statement_id`. | Phát hiện trùng sao kê, xử lý unmatched/partial/group match + phí ngân hàng, validator số dư/tiền tệ độc lập trong transaction. |
| `ACC-MF-05` / `ACC-FR-05` / `ACC-RQ-CORE-05` | `res.company`, `account.lock.exception` | `fiscalyear_lock_date`, `tax_lock_date`, `sale_lock_date`, `purchase_lock_date`, `hard_lock_date`. | Checklist đối soát trước khóa kỳ, ảnh chụp báo cáo bất biến (`erp.accounting.period.snapshot`), khóa trong transaction, mở lại kỳ có lý do & version báo cáo mới. |
| `ACC-MF-06` / `ACC-FR-06` / `ACC-AI-01` | `account.bank.statement.line`, `account.move.line` | Dữ liệu sao kê & bút toán mở (read-only input). | `erp.accounting.ai.run` + `erp.accounting.recon.proposal`: snapshot input, Top-3 nhóm ứng viên (`ledger_ids`, `score`, chênh lệch tiền/ngày, lý do), trạng thái `proposed`/`abstained`/`accepted`/`rejected`/`expired`. |
| `ACC-MF-07` / `ACC-FR-07` / `ACC-AI-02` | `account.move`, `account.move.line`, `account.payment` | Dòng thu/chi lịch sử, hóa đơn mở, hạn thanh toán, số dư tại cutoff. | `erp.accounting.ai.run` + `erp.accounting.cashflow.forecast`: forecast 4/8/12 tuần (`p10`/`p50`/`p90`), theo đơn vị/kịch bản, đối chiếu kế hoạch–thực tế, không tự tạo bút toán. |

## 2. Điểm kế thừa View & XML ID dự kiến

- Kế thừa `account.view_move_form` và `account.view_move_tree` để hiển thị trạng thái review bổ sung (`x_review_state`) mà không sửa luồng nút chuẩn `action_post` ngoài phạm vi kiểm tra quyền/policy.
- Menu & view riêng cho:
  - Quản lý snapshot khóa kỳ (`erp.accounting.period.snapshot`).
  - Hàng đợi tác vụ & đề nghị AI (`erp.accounting.ai.run`, `erp.accounting.recon.proposal`, `erp.accounting.cashflow.forecast`).

## 3. Kế hoạch Bảo mật, Quyền & Multi-Company

- **Tuần 1 (Skeleton hiện tại):** `erp_accounting_student.group_student` (implied `base.group_user`), `security/ir.model.access.csv`, `security/rules.xml`.
- **Sprint 2+:** Ánh xạ 3 tác nhân (Kế toán viên, Kế toán trưởng, Kiểm soát viên) với các nhóm native của `account` (`group_account_invoice`, `group_account_readonly`, `group_account_user`, `group_account_manager`) theo `docs/ROLE_MATRIX.md`.
- **Nguyên tắc:**
  - Không cấp ACL rộng lên model native cho tiện.
  - Mọi model custom mới đều có `company_id`, `owner_id` (khi owner-only), `ir.model.access.csv` và `ir.rule` theo `company_ids`.
  - Kiểm tra quyền tại server cho cả action button, RPC, export, download attachment và background job; không dùng `sudo()` để bỏ qua phân quyền.

## 4. Ràng buộc dữ liệu, Version, Concurrency & Background Job

- **Server-side Constraints:** Kiểm tra cân đối Nợ/Có, khóa kỳ, hạn mức duyệt chi, số dư còn mở bằng `@api.constrains` / validator trong ORM transaction (không chỉ `@api.onchange` hay `readonly` ở UI).
- **Snapshot & Optimistic Concurrency:**
  - Các model đề nghị/khóa kỳ mang `business_key`, `source_version`, `model_version`, `cutoff_at`, `state`.
  - Nếu bản ghi nguồn đổi `version` hoặc người dùng bị thu hồi quyền khi job đang chạy/chờ duyệt -> đề nghị tự chuyển `expired` và bị chặn áp dụng.
  - Hai request cùng `business_key` -> unique constraint DB / idempotent return, không tạo bút toán hoặc phân bổ trùng.
- **Background Jobs (AI & báo cáo nặng):**
  - Ở `ACC-2` đã xác nhận image `odoo:19.0` không cài sẵn `queue_job`. Sprint 2 sẽ chạy qua `ir.cron` + bảng `erp.accounting.ai.run` (lưu `job_uuid`, `idempotency_key`, `state`, `retry_count`, `timeout`, `error_message`, `actor_id`, `company_id`) hoặc tích hợp OCA `queue_job` nếu được Leader duyệt bổ sung.
  - Job và snapshot tạo trong cùng transaction; rollback không để job mồ côi.
  - Model AI chạy trên **model server nội bộ** (`LOCAL-01..03`), cấu hình allowlist nội bộ, có xử lý timeout/down/OOM mà không làm hỏng luồng kế toán gốc.

## 5. Kế hoạch Demo Data & Kiểm thử (Sprint 0 -> Sprint 4)

- **Tuần 1 (`ACC-4`):** `TestInstall` (`TransactionCase`, `@tagged("post_install", "-at_install")`) kiểm tra cài đặt, dependencies `base`/`account`, group `group_student`, sự tồn tại của các model native.
- **Sprint 2–4:**
  - Test ordinary users (`user_a`, `user_b`, `company_1`, `company_2`, khác module/thu hồi quyền/RPC/export).
  - Test các ca hợp lệ & ngoại lệ từ `EXAMPLES.md` (lệch 0.01, gửi lại sự kiện 3 lần, phân bổ đồng thời, khóa kỳ đồng thời, stale snapshot v1->v2).
  - Test tích hợp AI: ≥30 ca/task + chạy offline + giả lập model down/timeout + kiểm tra `abstained` và phân tích ≥20 ca lỗi.
