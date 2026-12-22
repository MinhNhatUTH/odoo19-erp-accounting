# ERP Accounting Student — Group G (Odoo 19.0 Community)

Dự án đồ án phân hệ **Kế toán (Accounting)** trên nền tảng **Odoo 19.0 Community** và **PostgreSQL 15**, triển khai theo quy trình Agile/Scrum và chuẩn tùy biến ERP + AI nội bộ.

## Thông tin dự án & Jira Sync

- **GitHub Repository:** https://github.com/minhnhatuth/odoo19-erp-accounting
- **Jira Space:** `ERP Accounting Student - Group G` (Project Key: `ACC`)
- **Addon chính:** `custom_addons/erp_accounting_student` (`depends`: `base`, `account`)

### Lộ trình Epic & Sprint 0 (Tuần 1: 19/12/2026 – 26/12/2026)

- **EPIC-1: Setup, G0 & Framework** *(Sprint 0 - Set Up: Chốt G0, dựng xong Git & skeleton Odoo 19.0, review xong Spec tuần 1)*
  - `ACC-1`: Khởi tạo Git repo gốc, cấu hình nhánh & rule bảo vệ nhánh, hướng dẫn fork/PR
  - `ACC-2`: Kiểm tra bản cài Odoo 19.0 thực tế để chốt phạm vi dependencies
  - `ACC-3`: Soạn và chốt tài liệu G0 Policy & Scope
  - `ACC-4`: Tạo khung skeleton module `erp_accounting_student` và cài test trên Odoo 19.0
  - `ACC-5`: Review bản khai báo trước code (Spec) và merge PR tuần 1 của nhóm
- **EPIC-2:** Core Accounting (`ACC-MF-01..05`, `ACC-RQ-CORE-01..05`)
- **EPIC-3:** AI-01 Bank Reconciliation Ranking (`ACC-MF-06`, `ACC-AI-01`)
- **EPIC-4:** AI-02 Cashflow Forecast (`ACC-MF-07`, `ACC-AI-02`)

## Thành viên nhóm

| Họ tên | MSSV | Vai trò | GitHub |
|---|---|---|---|
| Nguyễn Minh Nhật | 070206006644 | Nhóm trưởng (Leader), Scrum Master | [@MinhNhatUTH](https://github.com/MinhNhatUTH) |
| Hồ Khải Minh | 080207011508 | Nghiệp vụ ERP và Kiểm thử | [@minhphethuoc0507-cyber](https://github.com/minhphethuoc0507-cyber) |
| Thành viên phát triển addon | Cập nhật MSSV | Phát triển addon & AI | Cập nhật GitHub |

## Yêu cầu môi trường

- Docker Desktop + Docker Compose
- Git
- Python 3.12+ (nếu chạy script/test ngoài container)

## Khởi chạy nhanh với Docker Compose

1. Clone repository về máy:
   ```bash
   git clone https://github.com/minhnhatuth/odoo19-erp-accounting.git
   cd odoo19-erp-accounting
   ```
2. Tạo file cấu hình cục bộ (không commit lên Git):
   - Copy `.env.example` thành `.env`, đặt `ODOO_DB_PASSWORD`.
   - Copy `config/odoo.conf.example` thành `config/odoo.conf`, đặt `admin_passwd` khác mật khẩu DB.
3. Khởi động container:
   ```bash
   docker compose up -d
   docker compose ps
   ```
   Kiểm tra `db` ở trạng thái `healthy` và `web` đang chạy trên `http://127.0.0.1:8069`.
4. Cài đặt và chạy test skeleton `erp_accounting_student`:
   ```bash
   docker exec odoo-lab-web-1 odoo --stop-after-init --http-port=8071 -d acc_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student
   ```
   *(Lưu ý: không dùng `docker compose down -v` nếu muốn giữ database và filestore.)*

## Cấu trúc thư mục

```text
GroupG_Accounting/
├── .github/
│   └── PULL_REQUEST_TEMPLATE.md      # Mẫu PR đồng bộ Jira ACC-n
├── config/
│   └── odoo.conf.example             # Mẫu cấu hình Odoo 19.0
├── custom_addons/
│   └── erp_accounting_student/       # Skeleton addon Odoo 19.0
├── docs/
│   ├── ACC-2_ODOO_ENV_CHECK.md       # Báo cáo kiểm tra Odoo 19.0 & dependencies
│   ├── DATA_DICTIONARY.md            # Từ điển dữ liệu native & custom
│   ├── DEPLOYMENT.md                 # Hướng dẫn triển khai, backup & test
│   ├── G0.md                         # Tài liệu G0 Policy & Scope (ACC-3)
│   ├── GIT_WORKFLOW.md               # Quy trình nhánh, fork/PR & bảo vệ nhánh (ACC-1)
│   ├── ROLE_MATRIX.md                # Ma trận phân quyền & effective groups
│   ├── SPEC_PRECODE.md               # Bản khai báo trước code (ACC-5)
│   ├── SPRINT0_SYNC.md               # Bảng đối chiếu trạng thái Sprint 0 với Jira
│   ├── SRS.md                        # Đặc tả yêu cầu phần mềm (FR/MF/RQ/AC)
│   ├── SWD.md                        # Kiến trúc phần mềm & ranh giới AI nội bộ
│   └── TEST_PLAN.md                  # Kế hoạch kiểm thử & tiêu chí nghiệm thu
├── .env.example                      # Mẫu biến môi trường Docker
├── .gitignore
├── compose.yaml                      # Docker Compose (odoo:19.0 + postgres:15)
├── CONTRIBUTING.md                   # Hướng dẫn đóng góp & Definition of Done
└── README.md
```

## Quy ước làm việc & Definition of Done

Xem chi tiết tại [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md) và [CONTRIBUTING.md](CONTRIBUTING.md):
- Mỗi task Jira làm trên branch riêng từ `dev` hoặc `main` (hoặc fork cá nhân): `ACC-<n>-mo-ta-ngan`.
- Commit theo chuẩn: `ACC-<n>: mo ta ngan gon`.
- Mọi thay đổi vào `main` đều qua Pull Request, đính kèm bằng chứng test, và chỉ Leader review/merge.
