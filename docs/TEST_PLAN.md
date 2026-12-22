# TEST_PLAN — Kế hoạch kiểm thử (`erp_accounting_student`)

## 1. Phạm vi kiểm thử theo từng giai đoạn

| Giai đoạn | Loại test | Nội dung kiểm chứng |
|---|---|---|
| **Sprint 0 (Tuần 1 — `ACC-4`)** | Smoke / Install / Upgrade (`TestInstall`) | Cài đặt/nâng cấp sạch `erp_accounting_student` trên `odoo:19.0` + `postgres:15`; xác nhận `base` & `account` installed; `group_student` tồn tại; các model native accounting khả dụng. |
| **Sprint 2 (`EPIC-2`: Core)** | `TransactionCase` & Concurrency | Kiểm tra 5 hợp đồng `ACC-RQ-CORE-01..05`: lệch `0.01` bị chặn; gửi cùng hóa đơn 3 lần chỉ tạo 1 công nợ; phân bổ đồng thời không vượt dư nợ; đối soát nhiều hóa đơn + phí rollback sạch khi lỗi; khóa kỳ chặn giao dịch phát sinh sau ngày khóa. |
| **Sprint 2–4 (Security)** | Ordinary User & Multi-company | User A/B cùng group, khác company, khác module, RPC trực tiếp, export, download attachment và thu hồi quyền giữa lúc xử lý. |
| **Sprint 3–4 (`EPIC-3` & `EPIC-4`: AI)** | Offline Eval & Integration | 2 baseline + 2 ablation mỗi task; group/chronological split; ≥30 ca tích hợp end-to-end/task; ≥20 ca lỗi phân tích; kịch bản model down/timeout/stale v1->v2. |

## 2. Lệnh chạy test chuẩn trên Docker Odoo 19.0

```bash
docker exec odoo-lab-web-1 odoo --stop-after-init --http-port=8071 -d acc_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student
```

**Tiêu chí đạt:** Exit code `0`, log hiển thị `0 failed, 0 error(s)`.
