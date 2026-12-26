# ACC-2 & ACC-3: Đối chiếu Odoo 19.0 & Đặc tả Yêu cầu (SRS)

## 1. Kết quả kiểm tra bản cài Odoo 19.0 Community (`ACC-2`)

Đã đối chiếu trực tiếp mã nguồn nhánh `19.0` của module public `account` trên Odoo 19.0 Community:

| Hạng mục nghiệp vụ | Phần Native có sẵn trên `account` (Odoo 19.0 Community) | Khoảng trống so với RQ đề tài (Phần nhóm phải Custom) |
| --- | --- | --- |
| **Phân quyền nền** | Có `res.groups.privilege` (`account.res_groups_privilege_accounting`), `group_account_readonly`, `group_account_invoice`, `group_account_basic`, `group_account_user`, `group_account_manager` và rule đa công ty `account_move_comp_rule`. | Chưa tách 3 role đúng hợp đồng đề bài (Kế toán viên bị chặn tự duyệt/vượt hạn mức, Kế toán trưởng duyệt/khóa kỳ, Kiểm soát viên đọc sổ & audit log). |
| **Bút toán (`ACC-MF-01`)** | Có `account.move` (`state`: `draft`, `posted`, `cancel`), `account.move.line`, kiểm tra cân đối cơ bản khi `action_post()`. | Chưa có bước trung gian **Chờ duyệt** (`approval_state`), chưa có khóa phiên bản `version_no` chống duyệt đè đồng thời, chưa có kiểm soát tách người lập–duyệt & hạn mức, chưa chặn sửa/reset bừa bãi sau ghi sổ kèm audit log. |
| **Hóa đơn công nợ (`ACC-MF-02`)** | `account.move` với `move_type in ('out_invoice', 'in_invoice', 'out_refund', 'in_refund')`, tự sinh dòng receivable/payable và tính thuế `account.tax`. | Chưa có khóa chống trùng sự kiện tích hợp `(company_id, business_key, source_version)` trả lại mã hạch toán cũ khi nhận sự kiện lặp 2–3 lần (`ACC-RQ-CORE-02`). |
| **Chi trả NCC (`ACC-MF-03`)** | Có `account.payment` và cơ chế reconcile dòng receivable/payable (`amount_residual`). | Chưa có luồng đề nghị/duyệt chi có hạn mức, kiểm tra khóa dòng chống 2 người phân bổ vượt `amount_residual` đồng thời và chống dùng 1 bằng chứng chi phân bổ trùng (`ACC-RQ-CORE-03`). |
| **Đối soát ngân hàng (`ACC-MF-04`)** | Chỉ có model `account.bank.statement` và `account.bank.statement.line` cơ bản (**không có** widget/engine đối soát tự động của gói Enterprise `account_accountant`). | Phải xây dựng phiên đối soát & dòng ghép nối custom trên `account.bank.statement.line` ↔ `account.move.line` hỗ trợ 1–1, 1–nhiều + phí ngân hàng, chống nạp sao kê trùng và validator tổng tiền độc lập (`ACC-RQ-CORE-04`). |
| **Khóa kỳ & Báo cáo (`ACC-MF-05`)** | `res.company` có trường `fiscalyear_lock_date`, `hard_lock_date`, `tax_lock_date` nhưng **không có** quy trình checklist đối soát, mở lại kỳ kèm lý do và ảnh chụp báo cáo bất biến. | Phải xây dựng model quản lý kỳ kế toán & snapshot số liệu bất biến (`erp.accounting.period` / `snapshot`) đồng bộ khóa trong transaction với `fiscalyear_lock_date` (`ACC-RQ-CORE-05`). |
| **2 tác vụ AI (`ACC-MF-06..07`)** | Không có sẵn; tuyệt đối không dùng AI thương mại/API cloud ngoài. | Tự huấn luyện 2 model nội bộ (`ACC-AI-01` Ranker & `ACC-AI-02` Quantile Multi-series Forecaster) tích hợp qua `erp.accounting.ai.run` & `erp.accounting.ai.proposal`. |

---

## 2. Ánh xạ Vòng đời Trạng thái Khái niệm → Thực tế Odoo 19.0

| Thực thể | Vòng đời yêu cầu (`REQUIREMENTS.md` mục 4) | Ánh xạ trường trên Odoo 19.0 (`erp_accounting_student`) |
| --- | --- | --- |
| **Bút toán** | Nháp → Chờ duyệt → Đã ghi sổ; Điều chỉnh bằng bút toán mới | Giữ nguyên `state` core (`draft`, `posted`, `cancel`); bổ sung `approval_state` (`draft` → `pending` → `approved` / `rejected`). Chỉ khi `approval_state == 'approved'` mới chuyển `state` sang `posted`. Điều chỉnh tạo `account.move` mới nối `origin_move_id`. |
| **Kỳ kế toán** | Mở → Đang đối soát → Đã khóa | Model `erp.accounting.period` với `state`: `open` → `reconciling` → `locked` (mở lại về `reconciling` phải qua wizard có `reopen_reason` và tăng version snapshot). |
| **Đối soát ngân hàng** | Chưa ghép → Đã ghép hoặc Cần kiểm tra | Trường trạng thái đối soát trên dòng sao kê / phiên đối soát: `unmatched` → `matched` / `exception` (kèm dòng phân bổ chi tiết & phí). |
| **Đề nghị AI** | Chờ chạy → Đề nghị / Từ chối đoán / Lỗi → Chấp nhận / Từ chối / Hết hạn | `erp.accounting.ai.proposal.state`: `pending` → `proposed` / `abstained` / `failed` → `accepted` / `rejected` / `expired`. |

---

## 3. Ma trận Truy vết Yêu cầu (`FR` ↔ `MF` ↔ `RQ` ↔ `AC`)

| Mã FR | Main Flow | Hợp đồng RQ | Tiêu chí chấp nhận (AC) | Sprint thực hiện |
| --- | --- | --- | --- | --- |
| Nền tảng | Phân quyền 3 role, khóa `version_no`, audit log | Mục 3, 4, 8, 14 | `ACC-10`: Chặn trái quyền ở server, chặn conflict version đồng thời | Sprint 1 (`ACC-10`) |
| `ACC-FR-01` | `ACC-MF-01`: Lập & duyệt bút toán thủ công | `ACC-RQ-CORE-01` | `ACC-AC-01`: Ghi sổ cân đối đúng 1 lần; lệch `0.01` bị chặn | Sprint 1 (`ACC-11`) |
| `ACC-FR-02` | `ACC-MF-02`: Ghi nhận công nợ từ hóa đơn | `ACC-RQ-CORE-02` | `ACC-AC-02`: Gửi cùng hóa đơn/version 2–3 lần chỉ tạo 1 công nợ | Sprint 1 (`ACC-12`) |
| `ACC-FR-03` | `ACC-MF-03`: Duyệt chi trả công nợ NCC | `ACC-RQ-CORE-03` | `ACC-AC-03`: 1 bằng chứng chi không phân bổ 2 lần, không vượt dư nợ | Sprint 1 (`ACC-13`) |
| `ACC-FR-04` | `ACC-MF-04`: Đối soát sao kê ngân hàng | `ACC-RQ-CORE-04` | `ACC-AC-04`: Đã ghép + chưa ghép = tổng sao kê; lỗi giữa bước rollback sạch | Sprint 2 |
| `ACC-FR-05` | `ACC-MF-05`: Khóa kỳ & báo cáo nội bộ | `ACC-RQ-CORE-05` | `ACC-AC-05`: Chặn phát sinh sau khóa kỳ trong transaction; tái lập đúng báo cáo từ snapshot | Sprint 2 |
| `ACC-FR-06` | `ACC-MF-06`: AI xếp hạng đối soát ngân hàng | `ACC-AI-01-RQ-01..10` | `ACC-AC-06`: Top-3 ứng viên + lý do + abstain; vượt 2 baseline, đủ 2 ablation & 30 ca test | Sprint 1 (Data) → Sprint 2–3 |
| `ACC-FR-07` | `ACC-MF-07`: AI dự báo dòng tiền | `ACC-AI-02-RQ-01..10` | `ACC-AC-07`: Forecast 4/8/12w (`p10/p50/p90`); vượt 2 baseline, đủ 2 ablation & 30 ca test | Sprint 3–4 |
