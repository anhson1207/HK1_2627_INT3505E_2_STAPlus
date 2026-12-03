# STAPlus CRM – Bộ dữ liệu demo

Dữ liệu tổng hợp, tiếng Việt, dành riêng cho môi trường demo của Công ty Thương mại CRM, doanh nghiệp giả lập kinh doanh thiết bị văn phòng và công nghệ. Mốc thời gian 29/11/2026, múi giờ Asia/Ho_Chi_Minh. Số tiền VND. Dữ liệu không lấy từ khách hàng thật; tên doanh nghiệp/cá nhân có thể trùng ngẫu nhiên. Không gọi, gửi email hay SMS ra ngoài.

## Các tệp
- `demo_data.json`: dữ liệu đầy đủ, các `ref` là mã tham chiếu ổn định để nhập liệu, không phải ID thật trong PostgreSQL.
- `summary.json`: số lượng, phân bố và kết quả kiểm tra tính nhất quán nội bộ.
- `generate.py`: mã Python 3 (không cần thư viện ngoài) sinh lại cùng bộ dữ liệu.
- `PROMPT_CODEX.md`: yêu cầu tích hợp vào source code thực tế.

## Tài khoản demo
Cùng một doanh nghiệp, trạng thái ACTIVE. ADMIN Nguyễn Anh Sơn: `admin@crm.example`. SALES `sales01@crm.example` đến `sales10@crm.example`. SUPPORT `support01@crm.example` đến `support10@crm.example`. Họ tên đầy đủ trong JSON, giữ đúng danh sách đã thống nhất. Mật khẩu được truyền từ biến môi trường dành riêng cho demo, không có mật khẩu trong JSON. Khi chạy cục bộ, cấu hình biến `DEMO_ADMIN_PASSWORD` = `Admin@123`, `DEMO_SALES_PASSWORD` = `Sales@123`, `DEMO_SUPPORT_PASSWORD` = `Support@123`. Không commit file môi trường thật; không dùng mật khẩu này trên môi trường công khai. Nếu tài khoản đã có, giữ nguyên mật khẩu và dữ liệu, báo cho người vận hành biết.

## Số lượng và quan hệ
- 200 Lead, 100 CONVERTED, 30 NEW, 30 CONTACTED, 25 QUALIFIED, 15 LOST. Mỗi SALES phụ trách 20 Lead, 10 Customer.
- 100 Customer từ đúng 100 Lead đã chuyển đổi, 300 ghi nhận tương tác (gọi điện/email/ghi chú). Lịch sử trước thời điểm chuyển đổi được kế thừa từ Lead.
- 80 Deal, gồm 40 WON, 10 LOST, 10 OPEN, 10 PROPOSAL, 10 NEGOTIATION. 80 Customer có Deal, 20 Customer chưa có Deal; tổng giá trị 40 Deal WON trong bộ dữ liệu là 3.966.928.000 VND (không đồng nhất với doanh thu đã thu tiền).
- 100 Ticket thuộc 40 Deal WON; mỗi SUPPORT nhận 10 Ticket. 25 OPEN, 25 IN_PROGRESS, 30 RESOLVED, 20 CLOSED; 20 HIGH, 50 MEDIUM, 30 LOW. Ticket đã đóng có CSAT; SLA có thể quá hạn để demo.
- 60 lịch chăm sóc, 20 mỗi nhóm LEAD/CUSTOMER/DEAL và 20 mỗi nhóm quá hạn/sắp đến/đã hoàn thành. `demoTiming` là nhãn mô tả, không nhất thiết là enum trong database.
- 100 thông báo (60 đọc, 40 chưa đọc), gắn tới đối tượng nghiệp vụ và người nhận hợp lệ.
- 30 hội thoại DIRECT không trùng cặp, 5 GROUP, 500 tin nhắn TEXT tiếng Việt; có thành viên, người gửi, mốc đọc và thời điểm.
- Thời gian nghiệp vụ trải khoảng 6 tháng. Nếu demo sau ngày tham chiếu, dịch đồng bộ mốc thời gian theo độ lệch giữa ngày seed và ngày tham chiếu, để lịch quá hạn/sắp tới vẫn đúng; không thay đổi thời gian dữ liệu đang có.

## Cách dùng
1. Giải nén vào thư mục riêng, chẳng hạn `scripts/demo-data/` trong repo. Đưa prompt trong `PROMPT_CODEX.md` cho Codex khi mở repo.
2. Codex phải đọc entity, migration, DTO, enum, service, cơ chế xác thực và cấu hình Docker thực tế trước khi viết importer. Các trường logic trong JSON không phải schema SQL hay payload API đã xác minh. Đặc biệt stage Deal, status Ticket, lịch, activity, notification, các liên kết customer/deal và chat phải ánh xạ đúng implementation.
3. Thử dry-run, backup, sau đó seed vào database demo riêng. Tạo organization và user trước, rồi Lead, Customer, lịch sử, Deal, Ticket, lịch, thông báo, conversation, participants, messages và cập nhật mốc đã đọc. Nếu workflow hiện tại tự tạo bản ghi hoặc notification khi convert/chốt deal, tận dụng chúng hoặc hợp nhất theo ref, không tạo bản ghi lần thứ hai. Giữ các ràng buộc nghiệp vụ, transaction theo service và không dùng FK chéo database.
4. Kiểm tra số lượng các bản ghi demo theo ref, kiểm tra quan hệ, đăng nhập theo 3 role, gọi API thật và xem Dashboard/Chat. Chạy seed lần hai để kiểm tra tính idempotent. Không xóa/truncate dữ liệu cũ, không reset sequence, không tự ý đổi schema hoặc ghi đè user có sẵn.

## Kịch bản trình diễn
- ADMIN: quản lý 21 tài khoản, thống kê, lọc nhân viên; xác minh role.
- SALES: xem Lead theo nguồn/trạng thái, mở Customer đã chuyển đổi, lịch sử tương tác, pipeline và nhắc lịch. Tạo thêm một Lead mới qua API thật để demo chuyển đổi.
- SUPPORT: mở ticket đang xử lý, xem ưu tiên/SLA, xử lý và đánh giá; phối hợp sales qua chat.
- Chat: chọn nhóm Bàn giao sau bán hoặc hội thoại SALES/SUPPORT; xem tin nhắn và chưa đọc.
- AI: dữ liệu chỉ phục vụ minh họa chức năng, không dùng làm bằng chứng về hiệu quả mô hình trên khách hàng thật; tránh dùng thông tin sau chuyển đổi làm feature dự đoán trước chuyển đổi.

Kiểm tra hiện có: script xác nhận số lượng, mã ref, liên kết, thời điểm cập nhật, trạng thái chuyển đổi, ticket gắn Deal WON, lịch chăm sóc và thành viên chat. Chưa chạy trên backend hiện tại, chưa tạo bản ghi trong database thực tế.
