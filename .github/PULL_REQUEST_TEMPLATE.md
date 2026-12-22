## Liên kết Jira
- Ticket: `ACC-`
- Epic: `EPIC-`

## Tóm tắt thay đổi
- 

## Bằng chứng kiểm thử trên Odoo 19.0
- Lệnh đã chạy:
  ```bash
  docker exec odoo-lab-web-1 odoo --stop-after-init --http-port=8071 -d acc_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student
  ```
- Kết quả:

## Checklist
- [ ] Đặt tên nhánh & commit đúng chuẩn `ACC-<n>`
- [ ] Không chứa `.env`, `config/odoo.conf`, mật khẩu hoặc dữ liệu nhạy cảm
- [ ] Đã chạy kiểm thử cài đặt / unit test sau lần sửa cuối
- [ ] Sẵn sàng để Leader review và merge
