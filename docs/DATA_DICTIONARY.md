# DATA_DICTIONARY — Từ điển dữ liệu (`erp_accounting_student`)

## 1. Đối tượng Native Odoo 19.0 sử dụng trực tiếp

| Model Native | Các field trọng tâm đã xác minh | Vai trò trong đồ án |
|---|---|---|
| `account.move` | `name`, `date`, `move_type`, `state` (`draft`/`posted`/`cancel`), `partner_id`, `currency_id`, `company_id`, `ref`, `line_ids` | Chứng từ bút toán thủ công (`entry`) và hóa đơn (`out_invoice`, `in_invoice`, credit notes). |
| `account.move.line` | `move_id`, `account_id`, `partner_id`, `debit`, `credit`, `balance`, `amount_currency`, `currency_id`, `amount_residual`, `reconciled`, `date_maturity` | Dòng Nợ/Có, công nợ còn mở và dữ liệu đầu vào cho đối soát/dự báo. |
| `account.payment` | `state` (`draft`/`in_process`/`paid`/`canceled`/`rejected`), `amount`, `currency_id`, `partner_id`, `journal_id`, `date` | Thanh toán công nợ nhà cung cấp/khách hàng (`ACC-MF-03`). |
| `account.bank.statement.line` | `move_id`, `journal_id`, `company_id`, `statement_id`, `payment_ref`, `partner_id`, `currency_id`, `amount`, `amount_residual`, `is_reconciled` | Dòng sao kê ngân hàng (`ACC-MF-04`, `ACC-AI-01`). |
| `res.company` | `currency_id`, `fiscalyear_lock_date`, `tax_lock_date`, `sale_lock_date`, `purchase_lock_date`, `hard_lock_date` | Đơn vị hạch toán và ngày khóa kỳ (`ACC-MF-05`). |

## 2. Đối tượng Custom dự kiến (thiết kế chi tiết ở Sprint 2–4)

> Lưu ý: Các model dưới đây là thiết kế dự kiến trong kế hoạch `CUSTOMIZATION.md`, chưa tạo ORM table ở Sprint 0 (tuần đầu chỉ dựng khung skeleton).

| Model dự kiến | Mục đích | Trường cốt lõi dự kiến |
|---|---|---|
| `erp.accounting.period.snapshot` | Ảnh chụp số liệu khóa kỳ bất biến (`ACC-MF-05`) | `company_id`, `period_start`, `period_end`, `version`, `state`, `locked_by`, `locked_at`, `reopen_reason`, `snapshot_hash`, `payload_json`. |
| `erp.accounting.ai.run` | Theo dõi tác vụ AI chạy nền & idempotency (`ACC-MF-06/07`) | `task_code` (`ACC-AI-01`/`02`), `business_key`, `source_version`, `model_version`, `cutoff_at`, `state` (`queued`/`running`/`proposed`/`abstained`/`failed`/`expired`), `actor_id`, `company_id`. |
| `erp.accounting.recon.proposal` | Đề nghị xếp hạng đối soát Top-3 (`ACC-AI-01`) | `run_id`, `statement_line_id`, `rank`, `candidate_move_line_ids`, `score`, `amount_diff`, `day_diff`, `reason`, `decision` (`pending`/`accepted`/`rejected`/`expired`). |
| `erp.accounting.cashflow.forecast` | Đề nghị dự báo dòng tiền 4/8/12 tuần (`ACC-AI-02`) | `run_id`, `company_id`, `scenario`, `horizon_week`, `inflow_p10/p50/p90`, `outflow_p10/p50/p90`, `balance_p50`, `actual_balance`. |
