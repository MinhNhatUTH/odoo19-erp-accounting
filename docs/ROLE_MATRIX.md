# ACC-3 & ACC-10: Ma trận phân quyền 3 tác nhân (Odoo 19.0 Role Matrix)

## 1. Cấu trúc Kế thừa Nhóm quyền trên Odoo 19.0

> **Lưu ý kiến trúc Odoo 19.0:** Odoo 19.0 đã loại bỏ `category_id` trực tiếp trên `res.groups`, thay bằng tầng `res.groups.privilege` (`privilege_id`), đồng thời đổi trường quan hệ trên `res.users` thành `group_ids` và trên `res.groups` thành `user_ids`.

Cây kế thừa nhóm quyền của `erp_accounting_student`:

- `erp_accounting_student.res_groups_privilege_student_accounting` (`res.groups.privilege`, gắn `base.module_category_accounting`)
  1. **`erp_accounting_student.group_student`** (*Accounting Student Base*)
     - Nhóm đánh dấu thành viên thuộc phạm vi phân hệ custom; kế thừa `base.group_user`.
  2. **`erp_accounting_student.group_auditor`** (*Kiểm soát viên / Auditor*)
     - `implied_ids`: `erp_accounting_student.group_student` + `account.group_account_readonly`.
     - Chỉ có quyền đọc sổ sách, chứng từ, snapshot báo cáo, đề nghị AI và nhật ký kiểm toán (`erp.accounting.audit.log`).
  3. **`erp_accounting_student.group_accountant_staff`** (*Kế toán viên / Accountant Staff*)
     - `implied_ids`: `erp_accounting_student.group_student` + `account.group_account_user` (trong Odoo 19.0 tự động kéo theo `account.group_account_basic`, `account.group_account_invoice` và `account.group_account_readonly`).
     - Có quyền lập chứng từ nháp, gửi duyệt, ghi nhận hóa đơn công nợ, chuẩn bị đề nghị chi và đối soát nháp trong đơn vị (`company_ids`) được giao.
  4. **`erp_accounting_student.group_chief_accountant`** (*Kế toán trưởng / Chief Accountant*)
     - `implied_ids`: `erp_accounting_student.group_accountant_staff` + `account.group_account_manager`.
     - Toàn quyền duyệt/từ chối và ghi sổ bút toán, duyệt chi vượt hạn mức, khóa/mở lại kỳ kế toán (kèm lý do audit), chấp nhận/từ chối đề nghị AI.

---

## 2. Ma trận Quyền hạn Chi tiết theo Hành động

| Nghiệp vụ / Thao tác | User ngoài phân hệ (`base.group_user`) | Kiểm soát viên (`group_auditor`) | Kế toán viên (`group_accountant_staff`) | Kế toán trưởng (`group_chief_accountant`) |
| --- | --- | --- | --- | --- |
| Xem bút toán, sổ tài khoản (`account.move` / `line`) cùng công ty | Không | Chỉ đọc (`Read`) | Đọc (`Read`) | Đọc (`Read`) |
| Tạo / Sửa bút toán ở trạng thái Nháp (`draft`) | Không | **Bị chặn tại Server** | Có (trong công ty được giao) | Có (trong công ty được giao) |
| Gửi duyệt bút toán (`action_submit_approval`) | Không | **Bị chặn** | Có (tăng `version_no`) | Có (tăng `version_no`) |
| Duyệt & Ghi sổ (`action_approve_and_post` / `action_post`) | Không | **Bị chặn** | Chỉ chứng từ dưới hạn mức & **không tự duyệt bài mình lập** | Có (kiểm tra `expected_version` & kỳ mở) |
| Từ chối duyệt (`action_reject_approval` có lý do) | Không | **Bị chặn** | Không | Có |
| Đưa bút toán đã ghi sổ về nháp (`button_draft`) hoặc Xóa | Không | **Bị chặn** | **Bị chặn** (phải lập bút toán điều chỉnh) | **Bị chặn sửa trực tiếp sổ đã chốt** (dùng đảo/điều chỉnh có audit) |
| Khóa kỳ & Mở lại kỳ kế toán (`ACC-MF-05`) | Không | Chỉ xem snapshot | Chỉ xem trạng thái kỳ | Có (Mở lại bắt buộc có lý do audit & tạo version mới) |
| Yêu cầu chạy gợi ý AI (`ACC-MF-06`, `ACC-MF-07`) | Không | Không | Có (trên hồ sơ công ty mình) | Có |
| Chấp nhận / Từ chối đề nghị AI (`proposal`) | Không | Chỉ xem trace & lý do | Không tự chốt vào sổ | Có (qua version check & validator) |
| Xem Nhật ký kiểm toán (`erp.accounting.audit.log`) | Không | Chỉ đọc (`Read`) | Đọc log trong công ty mình | Đọc log toàn công ty mình |
| Sửa / Xóa Nhật ký kiểm toán (`erp.accounting.audit.log`) | Không | **Cấm tuyệt đối** | **Cấm tuyệt đối** | **Cấm tuyệt đối** (Immutable log) |
| Truy cập dữ liệu của Công ty khác (`company_id not in company_ids`) | **Bị chặn** | **Bị chặn** | **Bị chặn** | **Bị chặn** |

---

## 3. Kiểm soát Bảo mật Bắt buộc tại Máy chủ (Server-side Enforcement)

1. **Không chỉ chặn trên UI:** Mọi hàm nghiệp vụ (`write`, `create`, `unlink`, `action_post`, `button_draft`, `action_submit_approval`, `action_approve_and_post`, `action_reject_approval`) đều kiểm tra nhóm quyền thực tế của `self.env.user` ở tầng ORM Python, chặn cả gọi trực tiếp qua JSON-RPC/XML-RPC, URL trực tiếp hay Export.
2. **Bảo vệ chế độ Chỉ đọc của Kiểm soát viên:** Nếu một user chỉ giữ vai trò `group_auditor` (không có `group_accountant_staff`/`group_chief_accountant`), tầng ORM chặn toàn bộ `create`/`write`/`unlink` và action làm biến đổi trạng thái trên `account.move` cũng như các model custom.
3. **Cấm lạm dụng `sudo()`:** Không dùng `sudo()` để vượt ACL hoặc Record Rules của ordinary user. Chỉ dùng ghi nhận audit log nội bộ sau khi quyền nghiệp vụ của user hiện tại đã được xác minh hợp lệ.
4. **Thu hồi quyền khi chạy tác vụ nền:** Worker trước khi ghi kết quả AI proposal phải kiểm tra lại user khởi tạo (`owner_id`) còn giữ group hợp lệ và còn quyền trên `company_id` của chứng từ nguồn; nếu quyền đã bị thu hồi hoặc `source_version` đã đổi, kết quả bị đánh dấu `expired`.
