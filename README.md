# ERP Accounting Student — Group G (Odoo 19.0)

Dự án custom phân hệ Kế toán (**Accounting**) trên nền tảng **Odoo 19.0 Community** (`account`), bao gồm 5 luồng nghiệp vụ cốt lõi (`ACC-MF-01` → `ACC-MF-05`) và 2 chức năng AI tự huấn luyện vận hành nội bộ (`ACC-AI-01`, `ACC-AI-02`).

## 1. Cấu trúc thư mục dự án

```text
GroupG_Accounting/
├── compose.yaml                          # Hạ tầng Docker: Odoo 19.0 + PostgreSQL 15
├── .env.example                          # Mẫu biến môi trường Docker
├── config/
│   └── odoo.conf.example                 # Mẫu cấu hình Odoo 19.0 (addons_path chuẩn)
├── custom_addons/
│   └── erp_accounting_student/           # Add-on chính của nhóm
│       ├── __init__.py
│       ├── __manifest__.py
│       ├── models/                       # Tách file theo từng luồng để tránh conflict
│       ├── security/                     # groups.xml, ir.model.access.csv, rules.xml
│       ├── views/                        # Kế thừa view gốc & view quản trị custom
│       ├── demo/                         # Dữ liệu demo có XML ID ổn định
│       └── tests/                        # TransactionCase kiểm thử theo ordinary user
└── docs/
    ├── DEPLOYMENT.md                     # Hướng dẫn chạy Docker, cài đặt & chạy unit test
    ├── G0.md                             # Chốt Policy nghiệp vụ, Idempotency & Gate G0 cho AI
    ├── ROLE_MATRIX.md                    # Ma trận phân quyền 3 tác nhân trên Odoo 19.0
    ├── SRS.md                            # Đối chiếu bản cài Odoo 19.0 & Ma trận truy vết FR/MF/RQ/AC
    └── SWD.md                            # Khai báo kỹ thuật trước code (Schema, XML ID, Job, Anti-conflict)
```

## 2. Quy trình làm việc nhóm trên Git (1 Leader + 4 Thành viên)

1. **Cấu trúc nhánh & Quyền Merge (`ACC-1`):**
   - `main`: Nhánh ổn định đã qua nghiệm thu từng Sprint. **Chỉ Leader được quyền merge**.
   - `develop`: Nhánh tích hợp PR hàng tuần của nhóm. **Chỉ Leader duyệt và merge PR**.
   - Thành viên làm việc trên **Fork cá nhân** (hoặc nhánh feature riêng theo quy ước), tuyệt đối không push thẳng lên `main`/`develop`.
2. **Quy ước đặt tên nhánh & Commit:**
   - Nhánh: `feat/ACC-<mã>-<mô-tả-ngắn>` (ví dụ: `feat/ACC-11-manual-journal-approval`, `feat/ACC-14-ai01-dataset-baselines`).
   - Commit: `[ACC-<mã>] <mô tả thay đổi>` (ví dụ: `[ACC-10] Setup 3 accounting roles and optimistic version lock`).
3. **Quy tắc chống xung đột (Anti-Conflict) cho Sprint 1:**
   - Leader đã dựng sẵn khung nền ở `ACC-10` (`models/account_move_base.py`, `models/audit_log.py`, `security/*`, `views/student_views.xml`).
   - Mỗi thành viên khi làm `ACC-11`, `ACC-12`, `ACC-13` tạo **file model và file test riêng** theo phân vùng trong [`docs/SWD.md`](docs/SWD.md), chỉ thêm dòng import vào `models/__init__.py` và `tests/__init__.py`.
4. **Điều kiện bắt buộc trước khi gửi Pull Request (PR Checklist):**
   - Module cài mới (`-i erp_accounting_student`) và nâng cấp (`-u erp_accounting_student`) không báo lỗi XML ID hay warning.
   - Toàn bộ unit test chạy pass với **ordinary user** (không dùng `sudo()` để bỏ qua phân quyền).
   - Ghi rõ mã `FR/MF/RQ/AC` đã hiện thực và các phần còn pending trong mô tả PR.

## 3. Tài liệu bắt buộc đọc trước khi code

- [Chốt Policy & Gate G0](docs/G0.md)
- [Ma trận phân quyền 3 tác nhân](docs/ROLE_MATRIX.md)
- [Đối chiếu Odoo 19.0 & Truy vết yêu cầu (SRS)](docs/SRS.md)
- [Thiết kế kỹ thuật & Khai báo trước code (SWD)](docs/SWD.md)
- [Hướng dẫn triển khai & Chạy kiểm thử](docs/DEPLOYMENT.md)
