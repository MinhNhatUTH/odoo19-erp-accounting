# SPRINT 0 SYNC — Đối chiếu hoàn thành Tuần 1 với Jira (`ERP Accounting Student - Group G`)

- **Sprint:** `Sprint 0 - Set Up` (`19 Dec – 26 Dec`, 15 story points)
- **Mục tiêu Sprint:** *Chốt G0, dựng xong Git & skeleton Odoo 19.0, review xong Spec tuần 1*
- **Epic:** `EPIC-1: Setup, G0 & Framework`

| Jira Key | Nội dung trên Jira | Story Points | Tài liệu / Mã nguồn đồng bộ trong Repo | Trạng thái |
|---|---|---|---|---|
| `ACC-1` | Khởi tạo Git repo gốc, cấu hình nhánh & rule bảo vệ nhánh, hướng dẫn fork/PR | 2 | [README.md](../README.md), [CONTRIBUTING.md](../CONTRIBUTING.md), [docs/GIT_WORKFLOW.md](GIT_WORKFLOW.md), [.github/PULL_REQUEST_TEMPLATE.md](../.github/PULL_REQUEST_TEMPLATE.md), [compose.yaml](../compose.yaml), [.env.example](../.env.example), [config/odoo.conf.example](../config/odoo.conf.example) | Done |
| `ACC-2` | Kiểm tra bản cài Odoo 19.0 thực tế để chốt phạm vi dependencies | 2 | [docs/ACC-2_ODOO_ENV_CHECK.md](ACC-2_ODOO_ENV_CHECK.md) (xác nhận `Odoo Server 19.0-20261203` Community, `account` có sẵn, `account_accountant`/`queue_job` không có sẵn, chốt `["base", "account"]`) | Done |
| `ACC-3` | Soạn và chốt tài liệu G0 Policy & Scope | 5 | [docs/G0.md](G0.md) (`G0-POL-01..08`, AI Gates `G0–G4`, Scope Lock & Out-of-Scope) | Done |
| `ACC-4` | Tạo khung skeleton module `erp_accounting_student` và cài test trên Odoo 19.0 | 3 | [custom_addons/erp_accounting_student/](../custom_addons/erp_accounting_student/__manifest__.py) (`__manifest__.py`, `groups.xml`, `ir.model.access.csv`, `rules.xml`, `student_views.xml`, `student_demo.xml`, `tests/test_install.py`) | Done |
| `ACC-5` | Review bản khai báo trước code (Spec) và merge PR tuần 1 của nhóm | 3 | [docs/SPEC_PRECODE.md](SPEC_PRECODE.md), [docs/SRS.md](SRS.md), [docs/ROLE_MATRIX.md](ROLE_MATRIX.md), [docs/DATA_DICTIONARY.md](DATA_DICTIONARY.md), [docs/SWD.md](SWD.md), [docs/TEST_PLAN.md](TEST_PLAN.md), [docs/DEPLOYMENT.md](DEPLOYMENT.md) | Done |

## Backlog các Sprint tiếp theo trên Jira (chưa code ở Tuần 1)

- `EPIC-2: Core Accounting (ACC-MF-01..05)`
- `EPIC-3: AI-01 Bank Reconciliation Ranking (ACC-MF-06)`
- `EPIC-4: AI-02 Cashflow Forecast (ACC-MF-07)`
