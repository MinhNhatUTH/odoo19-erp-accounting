# ROLE_MATRIX — Ma trận phân quyền (`erp_accounting_student`)

## 1. Tác nhân nghiệp vụ & Ánh xạ Group Odoo 19.0

| Tác nhân (`REQUIREMENTS.md`) | Group Native Odoo 19 (`account`) dự kiến | Group Custom (`erp_accounting_student`) | Phạm vi quyền |
|---|---|---|---|
| **Kế toán viên** | `account.group_account_invoice` / `account.group_account_user` | `erp_accounting_student.group_student` (+ role user ở Sprint 2) | Lập bút toán nháp, ghi nhận công nợ, đề nghị chi, đối soát, gửi yêu cầu gợi ý AI trong đơn vị (`company_id`) được giao. |
| **Kế toán trưởng** | `account.group_account_manager` | `erp_accounting_student.group_student` (+ role manager ở Sprint 2) | Duyệt ghi sổ (`ACC-MF-01`), duyệt chi vượt ngưỡng (`ACC-MF-03`), khóa/mở lại kỳ (`ACC-MF-05`), duyệt áp dụng đề nghị AI. |
| **Kiểm soát viên** | `account.group_account_readonly` | `erp_accounting_student.group_student` (+ role auditor ở Sprint 2) | Chỉ đọc sổ, nhật ký, snapshot báo cáo và log truy vết; không tạo/sửa/xóa bút toán hay ghi sổ. |

## 2. Nguyên tắc kiểm soát truy cập bắt buộc

1. **Multi-company Isolation:** Mọi model custom gắn `company_id` và `ir.rule` lọc theo `company_ids`.
2. **Owner-only Draft/Proposal (nếu áp dụng):** User B cùng group không đọc/sửa bản nháp/proposal riêng của User A khi chính sách quy định owner-only.
3. **Full Surface Check:** Kiểm tra quyền trên UI, ORM `search`/`read`/`write`, RPC JSON-RPC, export CSV/XLSX, download `ir.attachment` và background job.
4. **Revocation Safety:** Nếu thu hồi quyền hoặc đổi công ty của user khi job AI đang chạy, job/proposal bị đánh dấu `expired` và chặn áp dụng; không dùng `sudo()` để bỏ qua kiểm tra quyền.
