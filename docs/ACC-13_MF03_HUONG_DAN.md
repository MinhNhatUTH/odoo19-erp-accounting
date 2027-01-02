# ACC-13 — MF03: Duyệt chi và phân bổ công nợ nhà cung cấp

Hướng dẫn thực hành cho dự án Group G, Odoo 19.0 Community + PostgreSQL 15.
Truy vết: ACC-FR-03 / ACC-MF-03 / ACC-RQ-CORE-03 / ACC-AC-03.

## 1. Đọc nhiệm vụ trước khi chạy

Tài liệu PDF của lớp hướng dẫn Docker, cấu trúc addon, view XML, ORM, test TransactionCase và Git. Trong dự án thật, xem thêm docs/G0.md, docs/SRS.md, docs/SWD.md và docs/DEPLOYMENT.md. Bạn đang ở nhánh feat/ACC-13-mf03-vendor-payment. Không làm lại module kế toán từ đầu: kế thừa model nền account.payment, dùng account.move và account.move.line của Odoo, giữ nguyên 3 nhóm quyền và nhật ký ACC-10.

Bản ban đầu đã có approval_state, version_no, trường bằng chứng chi và các action gửi/duyệt/từ chối. Còn thiếu đích phân bổ, kiểm tra dư nợ, ràng buộc DB chống trùng, khóa công nợ chung, xác nhận ngân hàng, giao diện và tests.

## 2. Cài bản bổ sung vào repository CỦA BẠN

1. Giải nén gói bổ sung ACC-13 vào một thư mục tạm. Trong gói, custom_addons và docs là các đường dẫn tương ứng ở repo.
2. Mở thư mục dự án gốc trong VS Code, thư mục có compose.yaml.
3. Sao lưu 2 file MF03 cũ; chép các nội dung trong gói bổ sung vào đúng đường dẫn, chọn ghi đè đối với các file cùng tên. Không ghi đè .git, .env hoặc config/odoo.conf.
4. Kiểm tra nhánh:

        git status
        git branch --show-current

   Nếu đúng feat/ACC-13-mf03-vendor-payment thì không tạo nhánh mới. Nếu không đúng, lưu/commit các thay đổi đang làm rồi chuyển sang nhánh feature phù hợp.

### Các file trong gói

| Đường dẫn tương đối | Vai trò |
|---|---|
| custom_addons/erp_accounting_student/models/account_payment_mf03_vendor.py | Nghiệp vụ, bảo mật, constraint, khóa transaction, phân bổ native |
| custom_addons/erp_accounting_student/models/__init__.py | Đăng ký model |
| custom_addons/erp_accounting_student/views/payment_mf03_views.xml | View kế thừa payment form native |
| custom_addons/erp_accounting_student/__manifest__.py | Nạp view |
| custom_addons/erp_accounting_student/tests/test_mf03_vendor_payment.py | 7 automated tests |
| custom_addons/erp_accounting_student/tests/__init__.py | Nạp tests |
| docs/ACC-13_MF03_RACE_TEST.py | Kịch bản 2 transaction PostgreSQL thật |
| docs/ACC-13_MF03_HUONG_DAN.md | Hướng dẫn và checklist |

Tên test dùng đúng yêu cầu trên Jira; SWD cũ ghi test_acc13_mf03_vendor_payment.py, cần báo leader nếu nhóm yêu cầu thống nhất tên.

## 3. Hiểu luồng nghiệp vụ để bảo vệ bài

Ví dụ hóa đơn NCC đã ghi sổ 1.000.000 VND.

1. Kế toán viên lập phiếu chi 400.000 VND, chọn hóa đơn, mã CK-001.
2. Gửi duyệt: kiểm tra số tiền dương, mã chứng từ, cùng công ty/NCC/tiền tệ, còn dư nợ đủ. Trạng thái duyệt pending.
3. Người duyệt độc lập duyệt dưới 10.000.000 VND. Từ đúng 10.000.000 VND trở lên bắt buộc kế toán trưởng. Hạn mức tính theo tiền tệ công ty và có thể cấu hình bằng system parameter.
4. Sau duyệt: approval_state=approved, bank_confirmation_state=pending, state native=draft; dư nợ vẫn 1.000.000. Chưa ghi sổ, chưa reconcile.
5. Kế toán trưởng đối chiếu chứng từ ngân hàng (thao tác thủ công) rồi bấm Xác nhận ngân hàng & phân bổ.
6. Trong một transaction: kiểm tra quyền, khóa phiếu, khóa các dòng payable của hóa đơn, đọc lại amount_residual_currency, kiểm tra số tiền <= dư nợ, gọi Odoo core action_post(), lấy dòng payable của payment, reconcile() với các dòng nợ.
7. Nếu mọi thứ đúng, ghi mã trạng thái confirmed, người/thời điểm xác nhận, số tiền đã phân bổ, audit và transaction commit. Dư nợ còn 600.000. Bút toán cân đối và residual do Odoo tính, không gán tay.
8. Nếu vi phạm, raise UserError hoặc constraint exception; transaction không được tạo thanh toán/phân bổ dở dang.

**Ngữ nghĩa kế toán:** dùng outstanding payments account đúng cấu hình. Nếu chi chuyển khoản được ngân hàng xác nhận thủ công, MF03 xác nhận bằng chứng và thực hiện phân bổ. Nếu journal dùng tài khoản chi trung gian, native state của Odoo vẫn có thể là In Process cho đến khi đối soát sao kê, không tự ép thành Paid. Việc đối soát sao kê thực tế thuộc luồng MF04.

### Tách khoản trả trước

Hóa đơn còn 1.000.000, thực tế dự định trả 1.200.000: phiếu phân bổ 1.200.000 bị chặn. Tạo phiếu chi vào nợ 1.000.000 với mã riêng; tạo phiếu trả trước 200.000 với mã riêng và đánh dấu Khoản trả trước riêng, không chọn hóa đơn. Khoản trả trước dùng payment độc lập native, không giảm residual hóa đơn trong MF03. Nếu chỉ có một tham chiếu giao dịch ngân hàng cho nhiều khoản, cần quy ước mã phân bổ/chứng từ con với leader; hiện thiết kế một mã = một phiếu.

### Chống trùng

models.Constraint UNIQUE(company_id, payment_proof_key): PostgreSQL chặn duplicate thật, không chỉ search() trước khi create. Mã chuẩn hóa strip().upper(). Mã giống nhau trong hai công ty độc lập có thể tồn tại. Trước khi gửi duyệt mã không được rỗng; một mã chỉ dùng một phiếu trong công ty. Gọi lại action xác nhận cùng phiếu đã hoàn tất không tạo bút toán thứ hai (nếu có expected_version cũ sẽ báo reload).

### Chống race condition

Khóa chỉ account_payment là chưa đủ: phiếu A và B khác ID nhưng chung hóa đơn. Khóa các account_move_line payable bằng SELECT ... FOR UPDATE NOWAIT theo thứ tự ID ổn định:

    SELECT id
    FROM account_move_line
    WHERE id IN (...)
    ORDER BY id
    FOR UPDATE NOWAIT;

A khóa trước; B nhận lỗi lock busy và phải thử lại. Sau khi A commit, residual đổi từ 1.000.000 xuống 200.000; B thử phân bổ 800.000 bị chặn vì vượt dư nợ. Với isolation repeatable read, nếu PostgreSQL báo serialization failure do snapshot cũ, request phải rollback và thực hiện lại trong transaction mới. Không nuốt lỗi rồi tiếp tục ghi. Khóa và reconcile nằm chung transaction; không commit tay trong model.

## 4. Dựng / chạy môi trường Docker

Nếu đã chạy dự án thì không cần dựng lại.

Trong VS Code chọn Terminal > New Terminal, đứng ở thư mục có compose.yaml. Mở Docker Desktop, đợi Engine running.

    docker version
    docker compose version
    docker compose ps

Lần đầu nếu thiếu .env hoặc config/odoo.conf, tạo từ mẫu (không ghi đè cấu hình đang dùng):

Windows PowerShell:

    if (!(Test-Path .env)) { Copy-Item .env.example .env }
    if (!(Test-Path config/odoo.conf)) { Copy-Item config/odoo.conf.example config/odoo.conf }

macOS / Linux:

    test -f .env || cp .env.example .env
    test -f config/odoo.conf || cp config/odoo.conf.example config/odoo.conf

Chạy:

    docker compose up -d
    docker compose ps
    docker compose logs --tail=80 web

Mở http://127.0.0.1:8069 (nếu ODOO_PORT sửa, dùng đúng cổng trong .env). Tạo DB demo/lab nếu chưa có bằng database manager. Không dùng cơ sở dữ liệu thật.

Xem danh sách DB:

    docker compose exec db psql -U odoo -d postgres -c "\l"

Nếu POSTGRES_USER trong .env khác odoo, thay bằng giá trị thực. Đừng gửi mật khẩu lên Git.

### Cài module trên database test mới

    docker compose run --rm web odoo -d erp_acc_mf03_test -i erp_accounting_student --stop-after-init --no-http

### Nâng cấp module trên database ĐÃ CÀI

Thay TEN_DB bằng tên DB đúng; chỉ chạy trên DB thử nghiệm.

    docker compose stop web
    docker compose run --rm web odoo -d TEN_DB -u erp_accounting_student --stop-after-init --no-http
    docker compose up -d web

Không dùng docker compose down -v: lệnh đó xóa volume dữ liệu.
Nếu lỗi unique constraint khi upgrade trên DB cũ, kiểm tra trùng proof đang có và giải quyết chứng từ nghiệp vụ hợp lệ trước khi upgrade lại; không xóa hàng loạt.

## 5. Cấu hình để demo trên UI

1. Đăng nhập database lab; đảm bảo addon đã cài/nâng cấp.
2. Settings > Users & Companies > Users. Tạo 3 tài khoản nội bộ ở CÙNG công ty: staff1, staff2, chief. Gán nhóm ERP Student Accounting tương ứng Accountant Staff / Chief Accountant. Kiểm soát viên chỉ đọc. Không demo tất cả bằng admin, vì không chứng minh maker-checker.
3. Accounting/Invoicing > Configuration > Journals. Tạo hoặc chỉnh bank journal, payment method Manual, cấu hình Outstanding Payments account (tài khoản trung gian chi, cho phép reconcile; không để trống). Odoo 19 có thể không sinh bút toán thanh toán nếu thiếu outstanding account.
4. Vendors > Bills > New. Nhà cung cấp test, ngày hóa đơn, dòng dịch vụ số tiền 1.000.000, tài khoản chi phí, thuế 0 hoặc bỏ thuế cho dễ kiểm thử. Ghi sổ bằng chief.
5. Vendors > Payments > New (không dùng wizard Pay tiêu chuẩn của hóa đơn trong bản này). Chọn Send, Vendor, nhà cung cấp, bank journal, manual payment method, amount, currency; khối MF03 xuất hiện. Chọn hóa đơn và proof.
6. Staff1 Save > Gửi duyệt chi. Đăng nhập staff2 > mở phiếu đó > Duyệt chi. Nếu >= hạn mức thì chief duyệt, staff2 không được.
7. Mở hóa đơn và chứng minh dư nợ chưa giảm. Phiếu có badge Đã duyệt, Chờ xác nhận ngân hàng.
8. Chief mở phiếu > Xác nhận ngân hàng & phân bổ. Hộp xác nhận nhắc kiểm tra chứng từ ngân hàng. Chỉ làm với dữ liệu demo. Mở Journal Entry và Bills smart button hoặc hóa đơn, kiểm tra residual và journal entry.
9. Vào nhật ký audit trong menu custom hoặc chế độ kỹ thuật để kiểm tra action submit / approve_post / other, actor, phiên bản và reason. Action approve_post dùng enum audit chung của ACC-10 nhưng reason nêu rõ duyệt đề nghị chưa ghi sổ.

Lưu ý: các nút native Confirm/Validate cho outbound supplier bị chặn phía server. Đây là thiết kế đề nghị chi qua form Payments, không phải thay đổi wizard Pay. Các khoản thu customer không dùng MF03.

## 6. Chạy unit tests

Chạy trên DB test riêng đặt tên erp_acc_mf03_test. Nếu chưa có:

    docker compose run --rm web odoo -d erp_acc_mf03_test -i erp_accounting_student --test-enable --test-tags /erp_accounting_student:TestMF03VendorPayment --stop-after-init --no-http

Nếu đã cài, đổi -i thành -u:

    docker compose run --rm web odoo -d erp_acc_mf03_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student:TestMF03VendorPayment --stop-after-init --no-http

Chạy toàn bộ kiểm thử module trước PR:

    docker compose run --rm web odoo -d erp_acc_mf03_test -u erp_accounting_student --test-enable --test-tags /erp_accounting_student --stop-after-init --no-http

Đọc log: tìm tên TestMF03VendorPayment, số ca chạy, failures/errors. Không coi container exit là pass nếu log báo lỗi. Chụp terminal có kết quả thật.
Có thể lưu log trên Windows PowerShell bằng cách thêm: 2>&1 | Tee-Object mf03-test.log
macOS/Linux: thêm 2>&1 | tee mf03-test.log (nên bật set -o pipefail nếu cần mã lỗi pipeline).

| Case | Kết quả mong đợi |
|---|---|
| test_pending_bank_then_partial_payment | Sau duyệt vẫn draft/pending bank, 1 triệu; sau xác nhận chi 400.000 dư 600.000 |
| test_duplicate_proof_and_retry | Mã trùng khác hoa/thường bị chặn, retry không giảm thêm dư nợ |
| test_overpayment_and_separate_advance | Chi vượt nợ bị chặn, trả trước riêng không giảm dư nợ |
| test_two_approved_requests_recheck_remaining_at_confirmation | A chi 800.000, B chi 800.000 bị từ chối do dư 200.000 |
| test_lock_conflict_simulation | Mô phỏng PostgreSQL LockNotAvailable, không phát sinh bút toán |
| test_threshold_maker_checker_and_native_bypass | Chặn tự duyệt/vượt hạn mức, sửa trực tiếp control state |
| test_stale_version_and_auditor | Chặn stale version và kiểm soát viên gửi duyệt |

## 7. Kiểm thử thật hai transaction (bằng chứng nghiệm thu ACC-AC-03)

TransactionCase dùng savepoint, không chứng minh được độc lập hai kết nối chỉ bằng .with_user(). Script riêng tạo dữ liệu test committed trong DB chuyên dụng, chạy hai thread với hai cursor và hai ordinary chief users, giữ A chưa commit trong lúc B thử phân bổ. Không chạy script trên DB thật.

Cài mới DB riêng (tên bắt buộc):

    docker compose run --rm web odoo -d erp_acc_mf03_race -i erp_accounting_student --stop-after-init --no-http

macOS/Linux:

    docker compose run --rm -T web odoo shell -d erp_acc_mf03_race --no-http < docs/ACC-13_MF03_RACE_TEST.py

Windows PowerShell (dùng cmd redirection để giữ UTF-8 file):

    cmd /c "docker compose run --rm -T web odoo shell -d erp_acc_mf03_race --no-http < docs\ACC-13_MF03_RACE_TEST.py"

Kỳ vọng nếu script chạy thành công:

    A: (<PID A>, 'SUCCESS')
    B: (<PID B>, 'BLOCKED: ...')
    MF03_RACE PASS: 2 distinct PostgreSQL connections; 1 success, 1 blocked; allocated=800000; residual=200000

Đây là dòng **kỳ vọng**, không phải log đã chạy. Script tạo data test có hậu tố ngẫu nhiên, không dùng production; dữ liệu vẫn tồn tại trong DB disposable. Hai PID phải khác nhau. B thử lại sau A commit vẫn bị từ chối.

## 8. UAT và ảnh minh chứng để nộp

Dùng hóa đơn khác nhau cho từng ca nhằm tránh dư nợ bị thay đổi bởi ca trước.

| STT | Ca thực hành | Dữ liệu | Minh chứng cần chụp |
|---|---|---|---|
| 1 | Gửi duyệt | 400.000 / dư 1.000.000 | Form ở Chờ duyệt |
| 2 | Tự duyệt | maker tự bấm duyệt | Popup chặn |
| 3 | Hạn mức | 10.000.000, staff2 duyệt | Popup chỉ chief duyệt |
| 4 | Chờ chi | Đã duyệt 400.000 | badge, hóa đơn dư 1.000.000 |
| 5 | Chi thành công | chief xác nhận | Bút toán, dư 600.000, audit |
| 6 | Mã trùng | CK-001 dùng lần nữa | Lỗi constraint lưu phiếu |
| 7 | Vượt nợ | 1.200.000 / dư 1.000.000 | Popup yêu cầu tách trả trước |
| 8 | Trả trước | 200.000, không hóa đơn | Phiếu riêng, dư nợ không đổi |
| 9 | Hai giao dịch | 2 phiếu 800.000, dư 1 triệu | Log RACE PASS, 2 PID, dư 200.000 |
| 10 | Unit tests | test module | Tổng số ca, errors/failures thật |

## 9. Commit và Pull Request

Trước khi commit chạy git diff --ignore-space-at-eol (ZIP ban đầu có CRLF, Git có thể báo nhiều file đổi dòng). Chỉ stage file nhiệm vụ, tránh git add . vì có thể kéo file của người khác hoặc bí mật cấu hình.

    git add custom_addons/erp_accounting_student/models/account_payment_mf03_vendor.py custom_addons/erp_accounting_student/models/__init__.py
    git add custom_addons/erp_accounting_student/views/payment_mf03_views.xml custom_addons/erp_accounting_student/__manifest__.py
    git add custom_addons/erp_accounting_student/tests/test_mf03_vendor_payment.py custom_addons/erp_accounting_student/tests/__init__.py
    git add docs/ACC-13_MF03_RACE_TEST.py docs/ACC-13_MF03_HUONG_DAN.md
    git diff --cached --stat
    git commit -m "[ACC-13] Implement vendor payment approval and atomic allocation"
    git remote -v
    git push -u origin feat/ACC-13-mf03-vendor-payment

Chỉ push origin nếu đó là fork/remote bạn có quyền ghi. Không push main/develop, không force-push. Mở PR về nhánh tích hợp do leader chỉ định (README ghi develop; docs/GIT_WORKFLOW ghi dev hoặc main, hỏi leader). Ghi rõ mã truy vết, changes, các case verified, log/screenshot thực tế.

## 10. Giải thích khi giảng viên hỏi

- Vì sao dùng SQL constraint thay vì chỉ search? Vì hai transaction có thể cùng search thấy chưa tồn tại; unique DB là hàng rào cuối cùng.
- Vì sao khóa dòng nợ? Hai phiếu khác nhau có thể cùng chi một hóa đơn. Khóa payment riêng không serialize chung.
- Vì sao kiểm tra dư nợ ba lần? Khi gửi duyệt, duyệt và xác nhận vì dư nợ có thể thay đổi giữa thời điểm thao tác. Kiểm tra cuối có row lock mới có giá trị quyết định.
- Nếu ngân hàng chưa xác nhận? Native draft, badge pending, chưa post/reconcile.
- Dùng sudo không? nghiệp vụ dùng ordinary users; đọc cấu hình và log dùng cơ chế nội bộ có sẵn ACC-10.
- Vì sao không tự update amount_residual? Odoo tự tính từ partial/full reconcile, cần bảo toàn sổ kế toán.
- Khi cả A và B vượt tổng? A hoặc B nhận khóa trước có thể thành công; người còn lại bị chặn bởi lock hoặc số dư đã giảm.

## 11. Phạm vi và tình trạng xác minh

- Thiết kế một phiếu, một hóa đơn, có thể phân bổ nhiều dòng kỳ hạn của hóa đơn. Một proof duy nhất trong công ty. Phiếu và hóa đơn cùng tiền tệ; Odoo xử lý tỷ giá hạch toán. Không hỗ trợ chia một proof thực tế cho nhiều hóa đơn hoặc payment currency khác bill currency.
- Ngân hàng được xác nhận thủ công bởi Chief Accountant, không tích hợp API ngân hàng; native Paid/In Process phụ thuộc account và đối soát sao kê. Khoản trả trước riêng chưa tự dùng để cấn trừ hóa đơn khác.
- Không đặt chỗ dư nợ ở bước duyệt; chỉ quyết định phân bổ tại xác nhận. Không mở rộng MF01/MF02/MF04/MF05 hoặc triển khai đầy đủ cơ chế đảo/hoàn chi và đối soát ngoài luồng MF03.
- Chặn các đường action_post/action_validate/write state trực tiếp của account.payment outbound supplier. Những quy trình kế toán khác sẵn có (nhập bút toán tay, quản trị viên điều chỉnh đối soát, dữ liệu cũ) cần phối hợp chính sách/hook với nhóm để chống bypass toàn phân hệ. Đây là bản cho lab chưa qua nghiệm thu production.
- Đã phân tích source Odoo 19, kiểm tra cú pháp Python, XML, manifest/import, đích XPath. Môi trường tạo gói không có Docker/Odoo/PostgreSQL runtime, chưa thể chứng nhận install/upgrade, kết quả unit test hoặc race test. Bạn cần chạy các lệnh ở mục 4–7. Nếu lỗi, gửi log đầy đủ từ dòng ERROR đầu tiên đến traceback cuối để sửa đúng lỗi.

Tham khảo:
- Tài liệu lớp Odoo 19 ERP Docker Custom Module Guide, mục 9, 10.9, 12, 13.
- https://www.odoo.com/documentation/19.0/applications/finance/accounting/payments.html
- https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_payment.py
- https://github.com/odoo/odoo/blob/19.0/addons/account/views/account_payment_view.xml
