# Hướng dẫn đóng góp & Definition of Done (DoD)

Vui lòng đọc [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md) và [docs/G0.md](docs/G0.md) trước khi mở Pull Request.

## Nguyên tắc bắt buộc

1. **Đồng bộ Jira:** Mọi nhánh, commit và PR phải gắn đúng mã task `ACC-<n>`.
2. **Không commit bí mật:** Không đưa `.env`, `config/odoo.conf`, mật khẩu, token, API key hoặc database dump vào Git.
3. **Không dùng API AI bên thứ ba:** Hai chức năng AI (`ACC-AI-01`, `ACC-AI-02`) phải tự huấn luyện và chạy nội bộ.
4. **Bảo toàn giao dịch & phân quyền Odoo:** Mọi thao tác kiểm tra quyền và ràng buộc dữ liệu ở server; không dùng `sudo()` để bỏ qua phân quyền người dùng.

## Definition of Done (DoD)

- [ ] Code/tài liệu khớp phạm vi của ticket `ACC-<n>` trên Jira.
- [ ] Module `erp_accounting_student` cài đặt/nâng cấp sạch trên `odoo:19.0` + `postgres:15`.
- [ ] Test liên quan chạy đạt (`0 failed, 0 error(s)`) sau lần chỉnh sửa cuối cùng.
- [ ] Đã mở Pull Request đúng mẫu và được Leader review/merge.
