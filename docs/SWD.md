# SWD — Thiết kế kiến trúc phần mềm (`erp_accounting_student`)

## 1. Kiến trúc tổng thể (Sprint 0 Framework)

```text
+-------------------------------------------------------------------+
|                        Docker Compose (odoo-lab)                  |
|                                                                   |
|  +---------------------------+      +--------------------------+  |
|  |   Odoo 19.0 Community     |      |      PostgreSQL 15       |  |
|  |  custom_addons/           | <--> |  DB: odoo_lab / acc_test |  |
|  |  erp_accounting_student   | ORM  |  Transactions & Locks    |  |
|  +-------------+-------------+      +--------------------------+  |
|                |                                                  |
|                | HTTP/Internal RPC (Sprint 3–4, no external cloud)|
|                v                                                  |
|  +---------------------------+                                    |
|  | Local AI Inference Server | (ACC-AI-01 & ACC-AI-02 checkpoints)|
|  +---------------------------+                                    |
+-------------------------------------------------------------------+
```

## 2. Cấu trúc Module `custom_addons/erp_accounting_student`

- `__manifest__.py`: Khai báo dependencies tối thiểu đã kiểm chứng `["base", "account"]` và thứ tự nạp `groups.xml` -> `ir.model.access.csv` -> `rules.xml` -> `views/student_views.xml`.
- `models/`: Chứa phần mở rộng `_inherit` cho `account.move` / `account.payment` / `res.company` và các model proposal/snapshot mới (Sprint 2+).
- `security/`: Định nghĩa group riêng, ACL cho model mới và record rules đa công ty / owner.
- `views/`: Kế thừa view native (`account.view_move_form`, `account.view_move_tree`) và menu quản trị đề nghị/snapshot.
- `demo/`: Dữ liệu mẫu ổn định có XML ID cố định phục vụ kiểm thử.
- `tests/`: `TransactionCase` / `HttpCase` kiểm tra cài đặt, quyền ordinary user, concurrency, idempotency và tích hợp AI.

## 3. Ranh giới an toàn kiến trúc

1. **Không tạo bảng chứng từ song song:** Bút toán thật luôn nằm ở `account.move` / `account.move.line`.
2. **Tách trạng thái đề nghị và chứng từ thật:** AI chỉ tạo proposal riêng; mọi thao tác áp dụng phải qua server validator và xác nhận con người.
3. **AI nội bộ 100%:** Toàn bộ huấn luyện, đánh giá và suy luận diễn ra trên hạ tầng nhóm tự vận hành.
