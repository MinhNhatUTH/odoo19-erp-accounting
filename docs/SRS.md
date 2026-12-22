# SRS — Đặc tả yêu cầu phần mềm (`erp_accounting_student`)

- **Phiên bản:** 1.0 (Sprint 0 Baseline — Đồng bộ Jira `ACC`)
- **Phân hệ:** Kế toán (Accounting) trên Odoo 19.0 Community

## 1. Tóm tắt Yêu cầu Chức năng (`ACC-FR`)

| Mã FR | Mô tả yêu cầu | Main Flow | Epic Jira |
|---|---|---|---|
| `ACC-FR-01` | Lập, kiểm tra cân đối và duyệt ghi sổ bút toán thủ công; bút toán ghi sổ xuất hiện trong sổ tài khoản. | `ACC-MF-01` | `EPIC-2` |
| `ACC-FR-02` | Ghi nhận công nợ từ hóa đơn; gắn hóa đơn và bút toán nguồn; chống xử lý trùng sự kiện. | `ACC-MF-02` | `EPIC-2` |
| `ACC-FR-03` | Duyệt chi trả công nợ nhà cung cấp; lưu bằng chứng chi và phân bổ không vượt dư nợ. | `ACC-MF-03` | `EPIC-2` |
| `ACC-FR-04` | Đối soát sao kê ngân hàng; phân biệt rõ dòng đã ghép, ghép một phần/nhóm và chênh lệch. | `ACC-MF-04` | `EPIC-2` |
| `ACC-FR-05` | Khóa kỳ kế toán và lập báo cáo nội bộ tái lập được từ cùng ảnh chụp (snapshot). | `ACC-MF-05` | `EPIC-2` |
| `ACC-FR-06` | Xếp hạng Top-3 phương án đối soát ngân hàng bằng mô hình tự huấn luyện nội bộ (`ACC-AI-01`). | `ACC-MF-06` | `EPIC-3` |
| `ACC-FR-07` | Dự báo dòng tiền 4/8/12 tuần (`p10`/`p50`/`p90`) theo đơn vị/kịch bản bằng mô hình tự huấn luyện nội bộ (`ACC-AI-02`). | `ACC-MF-07` | `EPIC-4` |

## 2. Hợp đồng Nghiệp vụ Cốt lõi (`ACC-RQ-CORE`) & Tiêu chí Chấp nhận (`ACC-AC`)

- `ACC-RQ-CORE-01` / `ACC-AC-01`: Bút toán cân đối ghi sổ đúng 1 lần; bút toán lệch (ví dụ lệch `0.01`) bị chặn ở server và không đổi số dư.
- `ACC-RQ-CORE-02` / `ACC-AC-02`: Khóa duy nhất `(source, version)`; gửi cùng hóa đơn nhiều lần chỉ tạo 1 khoản công nợ; sửa nguồn đã ghi sổ phải đi qua bút toán điều chỉnh.
- `ACC-RQ-CORE-03` / `ACC-AC-03`: Một bằng chứng chi không phân bổ hai lần vào cùng khoản nợ; phân bổ đồng thời không vượt công nợ mở.
- `ACC-RQ-CORE-04` / `ACC-AC-04`: Hỗ trợ unmatched/partial/group match + phí ngân hàng; tổng đã ghép + chưa ghép = tổng sao kê; lỗi giữa bước rollback toàn phần.
- `ACC-RQ-CORE-05` / `ACC-AC-05`: Giao dịch sau ngày khóa bị chặn trong transaction; báo cáo cùng snapshot cho cùng kết quả; mở lại kỳ tạo phiên bản mới, không ghi đè bản cũ.
- `ACC-AC-06` / `ACC-AC-07`: Đáp ứng 10 RQ AI (`ACC-AI-01/02-RQ-01..10`), 2 baseline, 2 ablation, chống leakage, ≥30 ca tích hợp/task và chạy nội bộ không gọi API bên thứ ba.
