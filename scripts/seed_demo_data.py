#!/usr/bin/env python3
"""
Idempotent business demo data seeder for STAPlus CRM (Công ty Thương mại CRM).
Links strictly to the 21 real accounts created by DemoAccountSeeder in crm_db.

Usage:
  python3 scripts/seed_demo_data.py          # Idempotent seed (skips if data already exists)
  python3 scripts/seed_demo_data.py --force  # Re-seed business tables cleanly (keeps users & org)
"""

import hashlib
import os
import subprocess
import sys
import uuid


def _psql_base_cmd(db: str) -> tuple[list[str], dict[str, str]]:
    host = os.environ.get("DB_HOST", "localhost")
    port = os.environ.get("DB_PORT", "5432")
    user = os.environ.get("DB_USERNAME", os.environ.get("POSTGRES_USER", "postgres"))
    password = os.environ.get("DB_PASSWORD", os.environ.get("POSTGRES_PASSWORD", ""))
    env = os.environ.copy()
    if password:
        env["PGPASSWORD"] = password
    cmd = ["psql", "-h", host, "-p", str(port), "-U", user, "-d", db, "-v", "ON_ERROR_STOP=1"]
    return cmd, env


def run_psql(db: str, sql: str) -> str:
    base_cmd, env = _psql_base_cmd(db)
    res = subprocess.run(
        base_cmd + ["-t", "-A", "-c", sql],
        capture_output=True,
        text=True,
        env=env,
    )
    if res.returncode != 0:
        print(f"[ERROR] psql ({db}) failed:\n{res.stderr}", file=sys.stderr)
        sys.exit(1)
    return res.stdout.strip()


def run_psql_script(db: str, sql: str) -> None:
    base_cmd, env = _psql_base_cmd(db)
    res = subprocess.run(
        base_cmd,
        input=sql,
        capture_output=True,
        text=True,
        env=env,
    )
    if res.returncode != 0:
        print(f"[ERROR] psql script ({db}) failed:\n{res.stderr}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    force = "--force" in sys.argv

    # 1. Resolve real user IDs from crm_db
    raw_users = run_psql("crm_db", "SELECT email || '|' || id || '|' || username || '|' || full_name FROM users ORDER BY id;")
    if not raw_users:
        print("[ERROR] No users found in crm_db. Start auth-service with APP_DEMO_SEED_ENABLED=true first.", file=sys.stderr)
        sys.exit(1)

    users = {}
    for line in raw_users.splitlines():
        email, uid, username, full_name = line.split("|", 3)
        users[email.lower()] = {"id": int(uid), "username": username, "full_name": full_name, "email": email}

    required = ["admin@crm.example", "sales01@crm.example", "support01@crm.example"]
    for req in required:
        if req not in users:
            print(f"[ERROR] Required demo account missing: {req}. Run auth-service with demo profile first.", file=sys.stderr)
            sys.exit(1)

    existing_leads = int(run_psql("crm_db", "SELECT count(*) FROM leads;") or "0")
    existing_deals = int(run_psql("sales_db", "SELECT count(*) FROM deals;") or "0")
    if (existing_leads > 0 or existing_deals > 0) and not force:
        print(f"[INFO] Demo business data already present (leads={existing_leads}, deals={existing_deals}). Use --force to re-seed.")
        return

    if force:
        print("[INFO] --force enabled: clearing business tables (preserving users & organization)...")
        run_psql_script("crm_db", "TRUNCATE TABLE leads, customers, customer_activities, company_invitations, audit_logs RESTART IDENTITY CASCADE;")
        run_psql_script("sales_db", "TRUNCATE TABLE deals, discount_requests, tickets, notifications, follow_up_reminders, analytics_activities, analytics_metric_snapshots RESTART IDENTITY CASCADE;")
        run_psql_script("chat_db", "TRUNCATE TABLE chat_attachments, chat_messages, chat_participants, chat_conversations, chat_user_presence RESTART IDENTITY CASCADE;")

    def uid(email: str) -> int:
        return users[email]["id"]

    def uname(email: str) -> str:
        return users[email]["full_name"]

    admin_id = uid("admin@crm.example")
    s1, s2, s3, s4, s5 = uid("sales01@crm.example"), uid("sales02@crm.example"), uid("sales03@crm.example"), uid("sales04@crm.example"), uid("sales05@crm.example")
    s6, s7, s8, s9, s10 = uid("sales06@crm.example"), uid("sales07@crm.example"), uid("sales08@crm.example"), uid("sales09@crm.example"), uid("sales10@crm.example")
    sp1, sp2, sp3, sp4, sp5, sp6 = uid("support01@crm.example"), uid("support02@crm.example"), uid("support03@crm.example"), uid("support04@crm.example"), uid("support05@crm.example"), uid("support06@crm.example")

    inv_code = "TMCRM-2026"
    inv_hash = hashlib.sha256(inv_code.encode("utf-8")).hexdigest()

    # =========================================================================
    # 2. SEED crm_db (Leads, Customers, Customer Activities, Invitation, Audit)
    # =========================================================================
    crm_sql = f"""
    INSERT INTO company_invitations (code, token_hash, created_by, max_uses, use_count, status, expires_at, notes, created_at)
    VALUES (
        '{inv_code}', '{inv_hash}', {admin_id}, 50, 0, 'ACTIVE',
        NOW() + INTERVAL '90 days',
        'Mã mời nhân viên chính thức của Công ty Thương mại CRM năm 2026',
        NOW() - INTERVAL '10 days'
    ) ON CONFLICT (code) DO NOTHING;

    INSERT INTO leads (full_name, email, phone, company, source, status, assigned_user_id, notes, created_at, updated_at) VALUES
    -- 6 Leads cho sales01 (Trần Minh Đức)
    ('Lê Văn Hoàng', 'hoang.le@vinamed.vn', '0912345601', 'Công ty CP Dược phẩm Vinamed', 'WEBSITE', 'QUALIFIED', {s1}, 'Quan tâm gói phân phối thiết bị văn phòng & kho vận trị giá 400 triệu, sẵn sàng chuyển đổi thành khách hàng.', NOW() - INTERVAL '3 days', NOW() - INTERVAL '1 day'),
    ('Nguyễn Thị Lan Anh', 'lananh@hoaphat-trading.vn', '0912345602', 'Công ty TNHH Thương mại Hòa Phát Bắc', 'GOOGLE_ADS', 'CONTACTED', {s1}, 'Đã gửi bảng giá sỉ quý IV/2026, hẹn gọi xác nhận số lượng đặt hàng.', NOW() - INTERVAL '5 days', NOW() - INTERVAL '2 days'),
    ('Phạm Đình Khải', 'khai.pham@saigonretail.vn', '0912345603', 'Hệ thống Bán lẻ Sài Gòn Mart', 'ZALO', 'NEW', {s1}, 'Nhắn Zalo hỏi nguồn cung thiết bị POS và mã vạch cho 12 chi nhánh mới.', NOW() - INTERVAL '1 day', NOW() - INTERVAL '1 day'),
    ('Võ Thị Minh Tâm', 'tam.vo@thienlong-office.vn', '0912345604', 'Công ty CP Văn phòng phẩm Thiên Lộc', 'FACEBOOK', 'QUALIFIED', {s1}, 'Đã demo danh mục sản phẩm, đề nghị gửi hợp đồng nguyên tắc trong tuần này.', NOW() - INTERVAL '6 days', NOW() - INTERVAL '1 day'),
    ('Trịnh Quốc Việt', 'viet.trinh@minhkhanggroup.vn', '0912345605', 'Công ty CP Tập đoàn Minh Khang', 'REFERRAL', 'CONVERTED', {s1}, 'Đã chuyển đổi thành khách hàng VIP và ký hợp đồng gói thương mại toàn diện.', NOW() - INTERVAL '45 days', NOW() - INTERVAL '30 days'),
    ('Đinh Hải Yến', 'yen.dinh@anphatmed.vn', '0912345606', 'Công ty TNHH Thiết bị Y tế An Phát', 'WEBSITE', 'CONVERTED', {s1}, 'Đã chuyển đổi sang Customer & Deal cung ứng thiết bị kho lạnh.', NOW() - INTERVAL '32 days', NOW() - INTERVAL '20 days'),

    -- 12 Leads phân bổ cho sales02..sales10
    ('Bùi Quang Dũng', 'dung.bui@haiaulogistics.vn', '0913456701', 'Công ty CP Logistics Hải Âu', 'WEBSITE', 'CONVERTED', {s2}, 'Chuyển đổi thành công, đang triển khai đơn hàng thiết bị kho.', NOW() - INTERVAL '40 days', NOW() - INTERVAL '25 days'),
    ('Trần Ngọc Bích', 'bich.tran@dongadist.vn', '0913456702', 'Công ty TNHH Phân phối Đông Á', 'FACEBOOK', 'QUALIFIED', {s2}, 'Cần báo giá lô hàng tiêu dùng doanh nghiệp cuối năm.', NOW() - INTERVAL '4 days', NOW() - INTERVAL '1 day'),
    ('Ngô Văn Thành', 'thanh.ngo@songhongarch.vn', '0913456703', 'Công ty CP Kiến trúc Sông Hồng', 'REFERRAL', 'CONVERTED', {s3}, 'Giới thiệu từ đối tác cũ, đã lên hợp đồng cung cấp nội thất văn phòng.', NOW() - INTERVAL '55 days', NOW() - INTERVAL '35 days'),
    ('Lý Thị Hồng Nhung', 'nhung.ly@mekongfoods.vn', '0913456704', 'Công ty CP Thực phẩm Mekong', 'GOOGLE_ADS', 'CONTACTED', {s3}, 'Đang trao đổi điều khoản thanh toán công nợ 30 ngày.', NOW() - INTERVAL '8 days', NOW() - INTERVAL '3 days'),
    ('Hoàng Văn Cường', 'cuong.hoang@viettel-partner.vn', '0913456705', 'Công ty TNHH Giải pháp Hạ tầng Bắc Việt', 'EVENT', 'QUALIFIED', {s4}, 'Gặp tại triển lãm thương mại B2B Hà Nội, nhu cầu ngân sách ~600 triệu.', NOW() - INTERVAL '7 days', NOW() - INTERVAL '2 days'),
    ('Đào Thu Hà', 'ha.dao@sunrisefoods.vn', '0913456706', 'Công ty TNHH Thực phẩm Bình Minh', 'ZALO', 'NEW', {s5}, 'Yêu cầu catalog thiết bị bảo quản và đóng gói tự động.', NOW() - INTERVAL '2 days', NOW() - INTERVAL '2 days'),
    ('Phan Tấn Tài', 'tai.phan@danangport.vn', '0913456707', 'Công ty CP Thương mại Cảng Miền Trung', 'EMAIL', 'CONVERTED', {s6}, 'Đã ký hợp đồng thiết bị vận hành kho cảng.', NOW() - INTERVAL '70 days', NOW() - INTERVAL '50 days'),
    ('Mai Phương Thảo', 'thao.mai@greenfarm.vn', '0913456708', 'Công ty CP Nông sản Xanh Việt', 'FACEBOOK', 'LOST', {s7}, 'Khách chọn nhà cung cấp địa phương do yêu cầu giao trong 24h.', NOW() - INTERVAL '18 days', NOW() - INTERVAL '12 days'),
    ('Lương Minh Hiếu', 'hieu.luong@techzone.vn', '0913456709', 'Hệ thống Siêu thị Điện máy TechZone', 'GOOGLE_ADS', 'QUALIFIED', {s8}, 'Nhu cầu nhập sỉ phụ kiện thương mại số lượng lớn.', NOW() - INTERVAL '5 days', NOW() - INTERVAL '1 day'),
    ('Vũ Thị Kim Oanh', 'oanh.vu@phuongnamhotel.vn', '0913456710', 'Chuỗi Khách sạn Phương Nam', 'WEBSITE', 'CONTACTED', {s9}, 'Đang xin phê duyệt ngân sách mua sắm quý I/2027.', NOW() - INTERVAL '9 days', NOW() - INTERVAL '4 days'),
    ('Cao Xuân Trường', 'truong.cao@bachkhoa-edu.vn', '0913456711', 'Tập đoàn Giáo dục Bách Khoa', 'REFERRAL', 'CONVERTED', {s10}, 'Đã chuyển đổi và triển khai đơn hàng thiết bị giảng đường.', NOW() - INTERVAL '85 days', NOW() - INTERVAL '60 days'),
    ('Hồ Mỹ Duyên', 'duyen.ho@lotusretail.vn', '0913456712', 'Công ty TNHH Bán lẻ Sen Vàng', 'ZALO', 'CONTACTED', {s4}, 'Hẹn gửi mẫu sản phẩm và họp online thứ 4.', NOW() - INTERVAL '3 days', NOW() - INTERVAL '1 day'),

    -- 2 Leads chưa phân công (để Admin demo Phân bổ tự động Round-Robin)
    ('Tạ Quang Vinh', 'vinh.ta@namvietcorp.vn', '0914567801', 'Công ty CP Thương mại Nam Việt', 'WEBSITE', 'NEW', NULL, 'Đăng ký nhận tư vấn giải pháp cung ứng hàng hóa B2B qua form website.', NOW() - INTERVAL '4 hours', NOW() - INTERVAL '4 hours'),
    ('Chu Thị Thanh Vân', 'van.chu@diamondmall.vn', '0914567802', 'Trung tâm Thương mại Diamond Plaza', 'FACEBOOK', 'NEW', NULL, 'Để lại số điện thoại từ chiến dịch Facebook Ads tháng 11.', NOW() - INTERVAL '2 hours', NOW() - INTERVAL '2 hours');

    -- 14 Khách hàng doanh nghiệp B2B (IDs 1..14)
    INSERT INTO customers (full_name, email, phone, company, status, assigned_user_id, notes, created_at, updated_at) VALUES
    -- 5 Khách hàng của sales01 (Trần Minh Đức, IDs 1..5)
    ('Trịnh Quốc Việt', 'viet.trinh@minhkhanggroup.vn', '0912345605', 'Công ty CP Tập đoàn Minh Khang', 'ACTIVE', {s1}, 'Khách hàng VIP - ký hợp đồng cung ứng thiết bị & vật tư thương mại theo năm.', NOW() - INTERVAL '150 days', NOW() - INTERVAL '2 days'),
    ('Đinh Hải Yến', 'yen.dinh@anphatmed.vn', '0912345606', 'Công ty TNHH Thiết bị Y tế An Phát', 'ACTIVE', {s1}, 'Đối tác chiến lược mảng thiết bị bảo quản & vật tư y tế.', NOW() - INTERVAL '120 days', NOW() - INTERVAL '3 days'),
    ('Nguyễn Trọng Nghĩa', 'nghia.nguyen@vietbuild-supply.vn', '0912345607', 'Công ty CP Vật tư Thương mại Việt Phát', 'ACTIVE', {s1}, 'Đặt hàng định kỳ hàng quý, thanh toán đúng hạn.', NOW() - INTERVAL '95 days', NOW() - INTERVAL '5 days'),
    ('Lê Hoàng Yến', 'yen.le@fpt-retail-partner.vn', '0912345608', 'Công ty TNHH Phân phối Công nghệ Ánh Dương', 'ACTIVE', {s1}, 'Đang mở rộng thêm 4 điểm bán mới tại Hà Nội và Hải Phòng.', NOW() - INTERVAL '50 days', NOW() - INTERVAL '1 day'),
    ('Phạm Tuấn Kiệt', 'kiet.pham@goldentradings.vn', '0912345609', 'Công ty CP Xuất nhập khẩu Kim Long', 'ACTIVE', {s1}, 'Cần hỗ trợ tích hợp quy trình giao nhận và hóa đơn điện tử.', NOW() - INTERVAL '20 days', NOW() - INTERVAL '1 day'),

    -- 9 Khách hàng của sales02..sales10 (IDs 6..14)
    ('Bùi Quang Dũng', 'dung.bui@haiaulogistics.vn', '0913456701', 'Công ty CP Logistics Hải Âu', 'ACTIVE', {s2}, 'Khách hàng mảng kho vận, đặt lô xe nâng tay & máy quét mã vạch.', NOW() - INTERVAL '140 days', NOW() - INTERVAL '4 days'),
    ('Ngô Văn Thành', 'thanh.ngo@songhongarch.vn', '0913456703', 'Công ty CP Kiến trúc Sông Hồng', 'ACTIVE', {s3}, 'Mua sắm thiết bị văn phòng & nội thất cho dự án tòa nhà mới.', NOW() - INTERVAL '110 days', NOW() - INTERVAL '6 days'),
    ('Phan Tấn Tài', 'tai.phan@danangport.vn', '0913456707', 'Công ty CP Thương mại Cảng Miền Trung', 'ACTIVE', {s6}, 'Khách hàng lớn khu vực miền Trung.', NOW() - INTERVAL '135 days', NOW() - INTERVAL '10 days'),
    ('Cao Xuân Trường', 'truong.cao@bachkhoa-edu.vn', '0913456711', 'Tập đoàn Giáo dục Bách Khoa', 'ACTIVE', {s10}, 'Cung cấp thiết bị trình chiếu và cơ sở vật chất cho 6 cơ sở.', NOW() - INTERVAL '100 days', NOW() - INTERVAL '8 days'),
    ('Trần Đức Thịnh', 'thinh.tran@megamarket-north.vn', '0913456713', 'Hệ thống Siêu thị MegaMarket Miền Bắc', 'ACTIVE', {s2}, 'Hợp đồng khung cung ứng vật tư bán lẻ toàn hệ thống.', NOW() - INTERVAL '80 days', NOW() - INTERVAL '3 days'),
    ('Nguyễn Thị Thu Thủy', 'thuy.nguyen@vinafoods-dist.vn', '0913456714', 'Công ty CP Phân phối Thực phẩm VinaFoods', 'ACTIVE', {s4}, 'Đối tác phân phối chuỗi cung ứng lạnh.', NOW() - INTERVAL '65 days', NOW() - INTERVAL '5 days'),
    ('Đỗ Mạnh Hùng', 'hung.do@pacific-industrial.vn', '0913456715', 'Công ty TNHH Công nghiệp Thái Bình Dương', 'ACTIVE', {s5}, 'Đơn hàng máy móc phụ trợ nhà xưởng.', NOW() - INTERVAL '42 days', NOW() - INTERVAL '2 days'),
    ('Lê Minh Quang', 'quang.le@smartoffice.vn', '0913456716', 'Công ty CP Giải pháp Văn phòng Thông minh', 'ACTIVE', {s8}, 'Khách hàng mới ký kết tháng 10/2026.', NOW() - INTERVAL '28 days', NOW() - INTERVAL '4 days'),
    ('Vũ Ngọc Diệp', 'diep.vu@oldriver-trading.vn', '0913456717', 'Công ty TNHH Thương mại Sông Cũ', 'INACTIVE', {s7}, 'Tạm ngưng đơn hàng trong quý IV do tái cơ cấu kho.', NOW() - INTERVAL '165 days', NOW() - INTERVAL '30 days');

    -- Lịch sử tương tác Customer 360° (customer_activities)
    INSERT INTO customer_activities (customer_id, type, title, description, created_by, created_at) VALUES
    (1, 'MEETING', 'Họp ký kết hợp đồng khung năm 2026', 'Thống nhất danh mục 45 mã hàng thương mại, tiến độ giao làm 3 đợt và chính sách bảo hành 24 tháng.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '28 days'),
    (1, 'EMAIL', 'Gửi hồ sơ nghiệm thu & bàn giao đợt 1', 'Đã gửi biên bản bàn giao thiết bị và hướng dẫn liên hệ đội CSKH (Nguyễn Hà My) khi cần hỗ trợ.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '14 days'),
    (1, 'CALL', 'Gọi kiểm tra tiến độ lắp đặt chi nhánh 2', 'Khách phản hồi hài lòng về chất lượng hàng, nhờ hỗ trợ kỹ thuật cấu hình đồng bộ hóa đơn.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '2 days'),
    (2, 'MEETING', 'Khảo sát kho bảo quản cùng kỹ thuật', 'Đánh giá mặt bằng kho lạnh An Phát, chốt phương án thiết bị cảm biến nhiệt độ.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '18 days'),
    (2, 'EMAIL', 'Gửi đề xuất chiết khấu 15% cho đơn mở rộng', 'Khách đặt thêm 20 bộ cảm biến + tủ lưu trữ, đã trình Ban Giám đốc phê duyệt mức chiết khấu 15%.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '2 days'),
    (3, 'CALL', 'Trao đổi kế hoạch nhập hàng quý I/2027', 'Anh Nghĩa dự kiến tăng sản lượng thêm 25% so với quý IV.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '6 days'),
    (4, 'MEETING', 'Trình bày báo giá gói POS cho 4 chi nhánh mới', 'Chị Yến đánh giá cao SLA hỗ trợ 4 giờ của Công ty Thương mại CRM.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '4 days'),
    (5, 'NOTE', 'Ghi chú điều khoản thanh toán', 'Khách đề nghị xuất hóa đơn VAT tách theo từng kho nhận hàng.', '{uname("sales01@crm.example")}', NOW() - INTERVAL '3 days'),
    (6, 'MEETING', 'Bàn giao lô 50 máy quét mã vạch công nghiệp', 'Nghiệm thu đủ số lượng, kích hoạt bảo hành điện tử.', '{uname("sales02@crm.example")}', NOW() - INTERVAL '22 days'),
    (7, 'CALL', 'Xác nhận lịch giao nội thất văn phòng đợt 2', 'Giao hàng vào sáng thứ 6 tại tòa nhà Sông Hồng.', '{uname("sales03@crm.example")}', NOW() - INTERVAL '7 days'),
    (8, 'EMAIL', 'Gửi chứng từ CO/CQ lô hàng cảng miền Trung', 'Đã bàn giao đủ bộ chứng từ nhập khẩu và hóa đơn.', '{uname("sales06@crm.example")}', NOW() - INTERVAL '35 days'),
    (9, 'MEETING', 'Nghiệm thu dự án thiết bị giảng đường', 'Hoàn thành lắp đặt tại 6 cơ sở, khách đánh giá 5 sao.', '{uname("sales10@crm.example")}', NOW() - INTERVAL '45 days');

    -- Audit logs khởi tạo & vận hành
    INSERT INTO audit_logs (action, module, entity_type, entity_id, description, user_id, user_name, user_email, user_role, ip_address, status, details, timestamp) VALUES
    ('UPDATE', 'ORGANIZATION', 'Organization', '1', 'Khởi tạo hồ sơ doanh nghiệp Công ty Thương mại CRM', {admin_id}, '{uname("admin@crm.example")}', 'admin@crm.example', 'ADMIN', '127.0.0.1', 'SUCCESS', '{{"company":"Công ty Thương mại CRM"}}', NOW() - INTERVAL '15 days'),
    ('CREATE', 'AUTH', 'Invitation', '1', 'Tạo mã mời nhân viên chính thức TMCRM-2026', {admin_id}, '{uname("admin@crm.example")}', 'admin@crm.example', 'ADMIN', '127.0.0.1', 'SUCCESS', '{{"code":"TMCRM-2026"}}', NOW() - INTERVAL '10 days'),
    ('LOGIN', 'AUTH', 'User', '{s1}', 'Đăng nhập hệ thống với vai trò SALES', {s1}, '{uname("sales01@crm.example")}', 'sales01@crm.example', 'SALES', '127.0.0.1', 'SUCCESS', '{{"method":"PASSWORD"}}', NOW() - INTERVAL '2 hours'),
    ('LOGIN', 'AUTH', 'User', '{sp1}', 'Đăng nhập hệ thống với vai trò SUPPORT', {sp1}, '{uname("support01@crm.example")}', 'support01@crm.example', 'SUPPORT', '127.0.0.1', 'SUCCESS', '{{"method":"PASSWORD"}}', NOW() - INTERVAL '1 hour'),
    ('LOGIN', 'AUTH', 'User', '{admin_id}', 'Đăng nhập hệ thống với vai trò ADMIN', {admin_id}, '{uname("admin@crm.example")}', 'admin@crm.example', 'ADMIN', '127.0.0.1', 'SUCCESS', '{{"method":"PASSWORD"}}', NOW() - INTERVAL '30 minutes');
    """
    run_psql_script("crm_db", crm_sql)
    print("[OK] Seeded crm_db (20 leads, 14 customers, 12 activities, 1 invitation, 5 audit logs).")

    # =========================================================================
    # 3. SEED sales_db (Deals, Discount Requests, Tickets, Reminders, Notifications, Analytics)
    # =========================================================================
    sales_sql = f"""
    -- 16 Deals (rải đều 6 tháng gần nhất để biểu đồ Revenue & Performance lên đẹp)
    INSERT INTO deals (
        sales_id, customer_id, deal_name, owner, amount, stage, probability,
        expected_closing_date, description, discount_percent, approval_status,
        discount_reason, discount_approved_by, discount_approved_at, created_at, updated_at
    ) VALUES
    -- 6 Deals của sales01 (Trần Minh Đức)
    ({s1}, 1, 'Hợp đồng cung ứng thiết bị thương mại Minh Khang 2026', '{uname("sales01@crm.example")}', 890000000, 'WON', 100,
        TO_CHAR(NOW() - INTERVAL '12 days', 'YYYY-MM-DD'),
        'Cung cấp trọn gói thiết bị bán hàng, kho vận và hệ thống quản lý cho 8 chi nhánh Minh Khang.',
        10.0, 'APPROVED', 'Khách hàng VIP ký hợp đồng cam kết 24 tháng.', '{uname("admin@crm.example")}', NOW() - INTERVAL '15 days',
        NOW() - INTERVAL '40 days', NOW() - INTERVAL '12 days'),

    ({s1}, 3, 'Gói vật tư thương mại quý III–IV Việt Phát', '{uname("sales01@crm.example")}', 520000000, 'WON', 100,
        TO_CHAR(NOW() - INTERVAL '42 days', 'YYYY-MM-DD'),
        'Cung ứng vật tư đóng gói và thiết bị văn phòng định kỳ cho Tập đoàn Việt Phát.',
        5.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '70 days', NOW() - INTERVAL '42 days'),

    ({s1}, 2, 'Mở rộng hệ thống thiết bị kho lạnh An Phát (Giai đoạn 2)', '{uname("sales01@crm.example")}', 680000000, 'NEGOTIATION', 80,
        TO_CHAR(NOW() + INTERVAL '10 days', 'YYYY-MM-DD'),
        'Bổ sung 20 bộ cảm biến giám sát nhiệt độ và tủ lưu trữ đạt chuẩn GSP.',
        15.0, 'PENDING', 'Khách đặt gộp đơn hàng giai đoạn 2 + cam kết thanh toán 70% ngay khi ký.', NULL, NULL,
        NOW() - INTERVAL '16 days', NOW() - INTERVAL '1 day'),

    ({s1}, 4, 'Triển khai hệ thống POS cho 4 chi nhánh Ánh Dương', '{uname("sales01@crm.example")}', 450000000, 'PROPOSAL', 60,
        TO_CHAR(NOW() + INTERVAL '22 days', 'YYYY-MM-DD'),
        'Đề xuất gói thiết bị POS, máy in hóa đơn và phần mềm quản lý đồng bộ.',
        8.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '11 days', NOW() - INTERVAL '2 days'),

    ({s1}, 5, 'Cung ứng thiết bị quản trị kho XNK Kim Long', '{uname("sales01@crm.example")}', 320000000, 'QUALIFIED', 40,
        TO_CHAR(NOW() + INTERVAL '35 days', 'YYYY-MM-DD'),
        'Khảo sát nhu cầu thiết bị kiểm kê mã vạch cho 2 kho ngoại quan.',
        0.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '7 days', NOW() - INTERVAL '2 days'),

    ({s1}, 1, 'Gói bảo trì & nâng cấp phụ kiện Minh Khang 2027', '{uname("sales01@crm.example")}', 180000000, 'NEW', 20,
        TO_CHAR(NOW() + INTERVAL '50 days', 'YYYY-MM-DD'),
        'Cơ hội gia hạn dịch vụ bảo trì mở rộng cho năm 2027.',
        0.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '3 days', NOW() - INTERVAL '1 day'),

    -- 10 Deals của sales02..sales10 (rải đều từ tháng 6 -> tháng 11/2026)
    ({s2}, 6, 'Lô 50 máy quét mã vạch công nghiệp Hải Âu Logistics', '{uname("sales02@crm.example")}', 740000000, 'WON', 100,
        TO_CHAR(NOW() - INTERVAL '8 days', 'YYYY-MM-DD'),
        'Thiết bị kiểm kho tốc độ cao kèm chân đế sạc công nghiệp.',
        8.0, 'APPROVED', 'Đơn hàng số lượng lớn trên 50 thiết bị.', '{uname("admin@crm.example")}', NOW() - INTERVAL '12 days',
        NOW() - INTERVAL '35 days', NOW() - INTERVAL '8 days'),

    ({s2}, 10, 'Hợp đồng cung ứng vật tư bán lẻ MegaMarket Miền Bắc', '{uname("sales02@crm.example")}', 1150000000, 'WON', 100,
        TO_CHAR(NOW() - INTERVAL '72 days', 'YYYY-MM-DD'),
        'Cung cấp toàn bộ thiết bị quầy thu ngân và vật tư tiêu hao quý III.',
        12.0, 'APPROVED', 'Khách hàng chuỗi siêu thị quy mô lớn.', '{uname("admin@crm.example")}', NOW() - INTERVAL '78 days',
        NOW() - INTERVAL '105 days', NOW() - INTERVAL '72 days'),

    ({s3}, 7, 'Trang bị nội thất & thiết bị tòa nhà Sông Hồng', '{uname("sales03@crm.example")}', 640000000, 'WON', 100,
        TO_CHAR(NOW() - INTERVAL '102 days', 'YYYY-MM-DD'),
        'Trọn gói trang thiết bị hội nghị và văn phòng cho 5 tầng làm việc.',
        5.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '125 days', NOW() - INTERVAL '102 days'),

    ({s6}, 8, 'Thiết bị vận hành kho cảng Miền Trung', '{uname("sales06@crm.example")}', 920000000, 'WON', 100,
        TO_CHAR(NOW() - INTERVAL '132 days', 'YYYY-MM-DD'),
        'Cung cấp hệ thống cân điện tử, máy in tem vận đơn và thiết bị giám sát.',
        10.0, 'APPROVED', 'Hợp đồng trọng điểm khu vực miền Trung.', '{uname("admin@crm.example")}', NOW() - INTERVAL '140 days',
        NOW() - INTERVAL '155 days', NOW() - INTERVAL '132 days'),

    ({s10}, 9, 'Dự án thiết bị giảng đường Tập đoàn Bách Khoa', '{uname("sales10@crm.example")}', 810000000, 'WON', 100,
        TO_CHAR(NOW() - INTERVAL '160 days', 'YYYY-MM-DD'),
        'Màn hình tương tác và hệ thống âm thanh cho 6 cơ sở đào tạo.',
        7.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '175 days', NOW() - INTERVAL '160 days'),

    ({s4}, 11, 'Gói thiết bị bảo quản chuỗi lạnh VinaFoods', '{uname("sales04@crm.example")}', 560000000, 'NEGOTIATION', 75,
        TO_CHAR(NOW() + INTERVAL '14 days', 'YYYY-MM-DD'),
        'Đang thương thảo điều khoản bảo hành tận nơi và tiến độ giao hàng.',
        14.0, 'PENDING', 'Khách yêu cầu chiết khấu tương đương nhà cung cấp cạnh tranh.', NULL, NULL,
        NOW() - INTERVAL '19 days', NOW() - INTERVAL '2 days'),

    ({s5}, 12, 'Đơn hàng thiết bị phụ trợ nhà xưởng Thái Bình Dương', '{uname("sales05@crm.example")}', 490000000, 'PROPOSAL', 55,
        TO_CHAR(NOW() + INTERVAL '25 days', 'YYYY-MM-DD'),
        'Đã gửi hồ sơ chào giá cạnh tranh gồm 3 phương án cấu hình.',
        5.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '14 days', NOW() - INTERVAL '3 days'),

    ({s8}, 13, 'Gói thiết bị văn phòng thông minh SmartOffice', '{uname("sales08@crm.example")}', 290000000, 'QUALIFIED', 45,
        TO_CHAR(NOW() + INTERVAL '30 days', 'YYYY-MM-DD'),
        'Khách đã xác nhận nhu cầu và ngân sách, đang chờ lịch demo trực tiếp.',
        0.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '10 days', NOW() - INTERVAL '2 days'),

    ({s3}, 10, 'Mở rộng vật tư mùa cao điểm Tết 2027 MegaMarket', '{uname("sales03@crm.example")}', 410000000, 'NEW', 25,
        TO_CHAR(NOW() + INTERVAL '45 days', 'YYYY-MM-DD'),
        'Đơn hàng dự kiến phục vụ mùa mua sắm Tết Nguyên Đán.',
        0.0, 'NOT_REQUIRED', NULL, NULL, NULL,
        NOW() - INTERVAL '4 days', NOW() - INTERVAL '1 day'),

    ({s7}, 14, 'Cung ứng thiết bị kho Sông Cũ (Đợt 2)', '{uname("sales07@crm.example")}', 230000000, 'LOST', 0,
        TO_CHAR(NOW() - INTERVAL '25 days', 'YYYY-MM-DD'),
        'Khách tạm hoãn kế hoạch mở rộng kho trong quý IV.',
        10.0, 'REJECTED', 'Biên lợi nhuận thấp hơn ngưỡng quy định.', '{uname("admin@crm.example")}', NOW() - INTERVAL '30 days',
        NOW() - INTERVAL '55 days', NOW() - INTERVAL '25 days');

    -- Discount requests tương ứng cho các deal xin chiết khấu
    INSERT INTO discount_requests (deal_id, sales_id, manager_id, discount_percent, reason, status, created_at, decided_at) VALUES
    (1, {s1}, {admin_id}, 10.0, 'Khách hàng VIP ký hợp đồng cam kết 24 tháng.', 'APPROVED', NOW() - INTERVAL '16 days', NOW() - INTERVAL '15 days'),
    (3, {s1}, {admin_id}, 15.0, 'Khách đặt gộp đơn hàng giai đoạn 2 + cam kết thanh toán 70% ngay khi ký.', 'PENDING', NOW() - INTERVAL '1 day', NULL),
    (7, {s2}, {admin_id}, 8.0, 'Đơn hàng số lượng lớn trên 50 thiết bị.', 'APPROVED', NOW() - INTERVAL '13 days', NOW() - INTERVAL '12 days'),
    (12, {s4}, {admin_id}, 14.0, 'Khách yêu cầu chiết khấu tương đương nhà cung cấp cạnh tranh.', 'PENDING', NOW() - INTERVAL '2 days', NULL),
    (16, {s7}, {admin_id}, 10.0, 'Đề xuất giảm giá để giữ đơn hàng.', 'REJECTED', NOW() - INTERVAL '32 days', NOW() - INTERVAL '30 days');

    -- 12 Support Tickets (sales_id = customerId theo contract của support-service)
    INSERT INTO tickets (subject, description, priority, status, sales_id, support_id, assigned_to, sla_deadline, created_at, updated_at) VALUES
    -- 5 Tickets của support01 (Nguyễn Hà My)
    ('Lỗi đồng bộ hóa đơn điện tử tại chi nhánh 2 Minh Khang',
     'Sau khi bàn giao thiết bị đợt 1, máy POS tại chi nhánh 2 không tự đẩy hóa đơn điện tử lên cổng kế toán. Khách cần xử lý gấp trước giờ chốt ca.',
     'URGENT', 'OPEN', 1, {sp1}, '{uname("support01@crm.example")}', NOW() + INTERVAL '2 hours', NOW() - INTERVAL '2 hours', NOW() - INTERVAL '1 hour'),

    ('Hiệu chuẩn cảm biến nhiệt độ kho lạnh An Phát',
     'Khách hàng yêu cầu hướng dẫn hiệu chuẩn ngưỡng cảnh báo 2-8 độ C cho 5 bộ cảm biến vừa lắp đặt.',
     'HIGH', 'IN_PROGRESS', 2, {sp1}, '{uname("support01@crm.example")}', NOW() + INTERVAL '5 hours', NOW() - INTERVAL '3 hours', NOW() - INTERVAL '30 minutes'),

    ('Yêu cầu xuất lại chứng từ CO/CQ bản cứng cho Việt Phát',
     'Phòng kế toán Việt Phát cần bản sao công chứng bộ CO/CQ cho lô vật tư quý III để hoàn tất kiểm toán.',
     'MEDIUM', 'OPEN', 3, {sp1}, '{uname("support01@crm.example")}', NOW() + INTERVAL '18 hours', NOW() - INTERVAL '6 hours', NOW() - INTERVAL '2 hours'),

    ('Kiểm tra cảnh báo quá hạn bảo hành thiết bị quầy số 4 Minh Khang',
     'Cần đối soát lại serial thiết bị quầy số 4 bị lỗi hiển thị hạn bảo hành trên hệ thống.',
     'HIGH', 'IN_PROGRESS', 1, {sp1}, '{uname("support01@crm.example")}', NOW() - INTERVAL '3 hours', NOW() - INTERVAL '11 hours', NOW() - INTERVAL '4 hours'),

    ('Hướng dẫn sử dụng cổng tra cứu đơn hàng cho nhân sự mới Ánh Dương',
     'Đã gửi tài liệu hướng dẫn và tổ chức buổi training 30 phút qua Google Meet thành công.',
     'LOW', 'RESOLVED', 4, {sp1}, '{uname("support01@crm.example")}', NOW() + INTERVAL '10 hours', NOW() - INTERVAL '2 days', NOW() - INTERVAL '1 day'),

    -- 2 Tickets chưa phân công (để Support/Admin nhận xử lý khi demo)
    ('Bàn giao sau bán: Thiết lập tài khoản & đào tạo Hải Âu Logistics',
     'Deal 50 máy quét mã vạch vừa chốt Won, cần đội CSKH lên lịch bàn giao kỹ thuật và kích hoạt bảo hành.',
     'HIGH', 'OPEN', 6, NULL, NULL, NOW() + INTERVAL '6 hours', NOW() - INTERVAL '1 hour', NOW() - INTERVAL '1 hour'),

    ('Tư vấn đổi đầu đọc mã vạch sang phiên bản không dây Kim Long',
     'Khách hỏi thủ tục nâng cấp 5 máy quét có dây sang dòng Bluetooth trong gói hợp đồng mới.',
     'MEDIUM', 'OPEN', 5, NULL, NULL, NOW() + INTERVAL '20 hours', NOW() - INTERVAL '3 hours', NOW() - INTERVAL '3 hours'),

    -- 5 Tickets của support02..support06
    ('Bảo trì định kỳ hệ thống quầy thu ngân MegaMarket chi nhánh Cầu Giấy',
     'Kiểm tra nguồn dự phòng và cập nhật firmware cho 12 máy POS.',
     'MEDIUM', 'IN_PROGRESS', 10, {sp2}, '{uname("support02@crm.example")}', NOW() + INTERVAL '12 hours', NOW() - INTERVAL '10 hours', NOW() - INTERVAL '2 hours'),

    ('Thay thế dây cáp nguồn máy chiếu hội trường Sông Hồng',
     'Kỹ thuật đã mang phụ kiện thay thế tận nơi và nghiệm thu hoạt động ổn định.',
     'LOW', 'CLOSED', 7, {sp3}, '{uname("support03@crm.example")}', NOW() - INTERVAL '2 days', NOW() - INTERVAL '5 days', NOW() - INTERVAL '3 days'),

    ('Kiểm tra sai số cân điện tử kho Cảng Miền Trung',
     'Hỗ trợ hiệu chuẩn lại thông số loadcell qua TeamViewer cùng kỹ sư hiện trường.',
     'HIGH', 'RESOLVED', 8, {sp4}, '{uname("support04@crm.example")}', NOW() - INTERVAL '1 day', NOW() - INTERVAL '3 days', NOW() - INTERVAL '2 days'),

    ('Cấp bổ sung tài khoản truy cập cho cơ sở 6 Tập đoàn Bách Khoa',
     'Đã tạo tài khoản quản trị thiết bị và gửi email xác nhận cho trưởng phòng kỹ thuật.',
     'LOW', 'CLOSED', 9, {sp5}, '{uname("support05@crm.example")}', NOW() - INTERVAL '4 days', NOW() - INTERVAL '7 days', NOW() - INTERVAL '5 days'),

    ('Kiểm tra tiến độ vận chuyển lô hàng mẫu VinaFoods',
     'Phối hợp bộ phận kho xác nhận mã vận đơn và thời gian giao dự kiến sáng mai.',
     'MEDIUM', 'IN_PROGRESS', 11, {sp6}, '{uname("support06@crm.example")}', NOW() + INTERVAL '9 hours', NOW() - INTERVAL '5 hours', NOW() - INTERVAL '1 hour');

    -- 10 Follow-up Reminders (Quá hạn, Hôm nay, Sắp tới, Đã hoàn thành)
    INSERT INTO follow_up_reminders (user_id, title, description, due_at, status, entity_type, entity_id, entity_name, owner_name, created_at, updated_at) VALUES
    ({s1}, 'Gọi xác nhận báo giá gói kho lạnh với chị Hải Yến',
     'Trao đổi kết quả duyệt chiết khấu 15% và chốt lịch ký phụ lục hợp đồng.',
     TO_CHAR(NOW() + INTERVAL '2 hours', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'DEAL', 3, 'Mở rộng hệ thống thiết bị kho lạnh An Phát (Giai đoạn 2)', '{uname("sales01@crm.example")}', NOW() - INTERVAL '1 day', NOW()),

    ({s1}, 'Gửi hợp đồng nguyên tắc cho Văn phòng phẩm Thiên Lộc',
     'Đính kèm phụ lục chiết khấu thanh toán sớm và chính sách giao hàng 48h.',
     TO_CHAR(NOW() + INTERVAL '5 hours', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'LEAD', 4, 'Võ Thị Minh Tâm - Thiên Lộc', '{uname("sales01@crm.example")}', NOW() - INTERVAL '2 days', NOW()),

    ({s1}, 'Nhắc gọi lại anh Lê Văn Hoàng (Vinamed) chốt demo',
     'Đã hẹn gọi từ hôm qua để xác nhận danh sách thiết bị cần test thử.',
     TO_CHAR(NOW() - INTERVAL '18 hours', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'LEAD', 1, 'Lê Văn Hoàng - Dược phẩm Vinamed', '{uname("sales01@crm.example")}', NOW() - INTERVAL '3 days', NOW()),

    ({s1}, 'Chăm sóc sau bán hàng đợt 1 Tập đoàn Minh Khang',
     'Kiểm tra tình hình vận hành sau 2 tuần bàn giao và ghi nhận phản hồi CSAT.',
     TO_CHAR(NOW() + INTERVAL '2 days', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'CUSTOMER', 1, 'Công ty CP Tập đoàn Minh Khang', '{uname("sales01@crm.example")}', NOW() - INTERVAL '4 days', NOW()),

    ({s1}, 'Gửi hồ sơ năng lực cho Ánh Dương',
     'Đã gửi đầy đủ hồ sơ năng lực và báo giá chi tiết 4 chi nhánh.',
     TO_CHAR(NOW() - INTERVAL '3 days', 'YYYY-MM-DD"T"HH24:MI:SS'), 'COMPLETED', 'DEAL', 4, 'Triển khai hệ thống POS cho 4 chi nhánh Ánh Dương', '{uname("sales01@crm.example")}', NOW() - INTERVAL '5 days', NOW() - INTERVAL '3 days'),

    ({admin_id}, 'Phê duyệt yêu cầu chiết khấu 15% cho Deal An Phát',
     'Kiểm tra biên lợi nhuận gộp và ra quyết định duyệt/từ chối cho Trần Minh Đức.',
     TO_CHAR(NOW() + INTERVAL '3 hours', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'DEAL', 3, 'Mở rộng hệ thống thiết bị kho lạnh An Phát (Giai đoạn 2)', '{uname("admin@crm.example")}', NOW() - INTERVAL '1 day', NOW()),

    ({admin_id}, 'Phê duyệt yêu cầu chiết khấu 14% cho Deal VinaFoods',
     'Xem xét đề xuất của Phạm Quang Huy về gói thiết bị bảo quản chuỗi lạnh.',
     TO_CHAR(NOW() + INTERVAL '1 day', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'DEAL', 12, 'Gói thiết bị bảo quản chuỗi lạnh VinaFoods', '{uname("admin@crm.example")}', NOW() - INTERVAL '1 day', NOW()),

    ({admin_id}, 'Họp rà soát doanh số tháng 11/2026 toàn khối Kinh doanh',
     'Đánh giá tỷ lệ chuyển đổi Lead và tiến độ chốt các Deal giai đoạn Negotiation.',
     TO_CHAR(NOW() + INTERVAL '1 day 4 hours', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'CUSTOMER', 1, 'Công ty CP Tập đoàn Minh Khang', '{uname("admin@crm.example")}', NOW() - INTERVAL '2 days', NOW()),

    ({s2}, 'Xác nhận lịch bàn giao kỹ thuật với Hải Âu Logistics',
     'Phối hợp đội Support chốt nhân sự đi triển khai tại kho Hải Phòng.',
     TO_CHAR(NOW() + INTERVAL '4 hours', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'DEAL', 7, 'Lô 50 máy quét mã vạch công nghiệp Hải Âu Logistics', '{uname("sales02@crm.example")}', NOW() - INTERVAL '1 day', NOW()),

    ({s4}, 'Cập nhật báo giá phương án 2 cho VinaFoods',
     'Gửi bảng so sánh tổng chi phí sở hữu trong 3 năm.',
     TO_CHAR(NOW() + INTERVAL '1 day', 'YYYY-MM-DD"T"HH24:MI:SS'), 'PENDING', 'DEAL', 12, 'Gói thiết bị bảo quản chuỗi lạnh VinaFoods', '{uname("sales04@crm.example")}', NOW() - INTERVAL '2 days', NOW());

    -- 9 Notifications thật cho Admin, Sales01 và Support01
    INSERT INTO notifications (user_id, title, message, type, target_url, is_read, created_at) VALUES
    ({admin_id}, 'Yêu cầu duyệt chiết khấu 15%', 'Trần Minh Đức gửi đề xuất chiết khấu 15% cho Deal "Mở rộng hệ thống thiết bị kho lạnh An Phát".', 'DEAL', '/deals/3', false, NOW() - INTERVAL '45 minutes'),
    ({admin_id}, 'Yêu cầu duyệt chiết khấu 14%', 'Phạm Quang Huy gửi đề xuất chiết khấu 14% cho Deal "Gói thiết bị bảo quản chuỗi lạnh VinaFoods".', 'DEAL', '/deals/12', false, NOW() - INTERVAL '3 hours'),
    ({admin_id}, 'Chốt Deal thành công 740 triệu', 'Nguyễn Hoàng Nam vừa chốt thành công hợp đồng với Công ty CP Logistics Hải Âu.', 'DEAL', '/deals/7', true, NOW() - INTERVAL '1 day'),

    ({s1}, 'Phê duyệt chiết khấu thành công', 'Nguyễn Anh Sơn đã duyệt mức chiết khấu 10% cho hợp đồng Tập đoàn Minh Khang.', 'DEAL', '/deals/1', true, NOW() - INTERVAL '2 days'),
    ({s1}, 'Lead mới từ kênh Zalo', 'Khách hàng Phạm Đình Khải (Sài Gòn Mart) vừa được phân công cho bạn chăm sóc.', 'SYSTEM', '/leads/3', false, NOW() - INTERVAL '2 hours'),
    ({s1}, 'Nhắc hẹn chăm sóc sắp tới', 'Bạn có lịch gọi xác nhận báo giá với chị Đinh Hải Yến (An Phát) trong 2 giờ nữa.', 'FOLLOW_UP', '/reminders', false, NOW() - INTERVAL '20 minutes'),

    ({sp1}, 'Ticket khẩn cấp (URGENT) mới được gán', 'Ticket #1: Lỗi đồng bộ hóa đơn điện tử tại chi nhánh 2 Minh Khang — hạn SLA còn 2 giờ.', 'TICKET', '/tickets/1', false, NOW() - INTERVAL '1 hour'),
    ({sp1}, 'Cảnh báo vi phạm SLA Ticket #4', 'Ticket kiểm tra hạn bảo hành quầy số 4 Minh Khang đã quá hạn SLA 3 giờ.', 'TICKET', '/tickets/4', false, NOW() - INTERVAL '30 minutes'),
    ({sp1}, 'Bàn giao sau bán mới từ khối Kinh doanh', 'Deal Hải Âu Logistics (740 triệu) vừa chốt Won — vui lòng kiểm tra Ticket bàn giao #6.', 'TICKET', '/tickets/6', false, NOW() - INTERVAL '50 minutes');

    -- Analytics activities (Recent Activities feed)
    INSERT INTO analytics_activities (type, description, created_at) VALUES
    ('DEAL', 'Trần Minh Đức gửi yêu cầu duyệt chiết khấu 15% cho Deal "Mở rộng kho lạnh An Phát" (680 triệu)', NOW() - INTERVAL '45 minutes'),
    ('TICKET', 'Ticket khẩn cấp #1 ("Lỗi đồng bộ hóa đơn điện tử Minh Khang") được gán cho Nguyễn Hà My', NOW() - INTERVAL '2 hours'),
    ('DEAL', 'Nguyễn Hoàng Nam chốt thắng Deal "Lô 50 máy quét mã vạch Hải Âu Logistics" (740 triệu)', NOW() - INTERVAL '1 day'),
    ('LEAD', 'Tiếp nhận Lead mới từ Zalo: Phạm Đình Khải (Hệ thống Bán lẻ Sài Gòn Mart)', NOW() - INTERVAL '1 day 2 hours'),
    ('DEAL', 'Phạm Quang Huy chuyển Deal "Gói thiết bị bảo quản chuỗi lạnh VinaFoods" sang giai đoạn NEGOTIATION', NOW() - INTERVAL '2 days'),
    ('TICKET', 'Nguyễn Hà My hoàn thành xử lý Ticket #5 ("Hướng dẫn sử dụng cổng tra cứu Ánh Dương") đúng SLA', NOW() - INTERVAL '2 days 4 hours'),
    ('DEAL', 'Trần Minh Đức chốt thắng Deal "Hợp đồng cung ứng thiết bị Minh Khang 2026" (890 triệu)', NOW() - INTERVAL '12 days'),
    ('CUSTOMER', 'Chuyển đổi thành công khách hàng mới: Công ty CP Xuất nhập khẩu Kim Long', NOW() - INTERVAL '20 days');
    """
    run_psql_script("sales_db", sales_sql)
    print("[OK] Seeded sales_db (16 deals, 5 discount_requests, 12 tickets, 10 reminders, 9 notifications, 8 analytics activities).")

    # =========================================================================
    # 4. SEED chat_db (4 cuộc trò chuyện thực tế giữa nhân sự Công ty Thương mại CRM)
    # =========================================================================
    c1_m1, c1_m2, c1_m3 = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    c2_m1, c2_m2, c2_m3 = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    c3_m1, c3_m2 = str(uuid.uuid4()), str(uuid.uuid4())
    c4_m1, c4_m2 = str(uuid.uuid4()), str(uuid.uuid4())

    dk_admin_s1 = f"{min(admin_id, s1)}_{max(admin_id, s1)}"
    dk_s1_sp1 = f"{min(s1, sp1)}_{max(s1, sp1)}"

    chat_sql = f"""
    -- Conv 1: Nhóm toàn công ty
    INSERT INTO chat_conversations (id, type, name, creator_id, last_message_at, created_at, updated_at)
    VALUES (1, 'GROUP', 'Công ty Thương mại CRM — Kênh Chung', {admin_id}, NOW() - INTERVAL '1 hour', NOW() - INTERVAL '15 days', NOW() - INTERVAL '1 hour');

    INSERT INTO chat_participants (conversation_id, user_id, username, email, role, status, joined_at) VALUES
    (1, {admin_id}, 'admin', 'admin@crm.example', 'OWNER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {s1}, 'sales01', 'sales01@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {s2}, 'sales02', 'sales02@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {s3}, 'sales03', 'sales03@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {s4}, 'sales04', 'sales04@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {s5}, 'sales05', 'sales05@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {sp1}, 'support01', 'support01@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {sp2}, 'support02', 'support02@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {sp3}, 'support03', 'support03@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days'),
    (1, {sp4}, 'support04', 'support04@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '15 days');

    INSERT INTO chat_messages (conversation_id, sender_id, sender_name, type, content, client_message_id, created_at) VALUES
    (1, {admin_id}, '{uname("admin@crm.example")}', 'TEXT', 'Chào cả nhà! Hệ thống STAPlus CRM của Công ty Thương mại CRM đã chính thức vận hành đầy đủ từ Lead, Pipeline đến CSKH & SLA. Mọi người cập nhật tiến độ đơn hàng tháng 11 tại đây nhé!', '{c1_m1}', NOW() - INTERVAL '2 days'),
    (1, {s1}, '{uname("sales01@crm.example")}', 'TEXT', 'Dạ rõ sếp ơi! Đội Kinh doanh đã cập nhật xong toàn bộ Deal tháng 11, riêng hợp đồng Minh Khang (890 triệu) đã chốt Won và bàn giao sang nhóm chị Hà My ạ.', '{c1_m2}', NOW() - INTERVAL '1 day'),
    (1, {sp1}, '{uname("support01@crm.example")}', 'TEXT', 'Đội CSKH đã tiếp nhận hồ sơ Minh Khang và đang xử lý gấp Ticket #1 để đảm bảo đúng cam kết SLA trong chiều nay nhé mọi người!', '{c1_m3}', NOW() - INTERVAL '1 hour');

    -- Conv 2: Nhóm bàn giao Sales <-> CSKH Minh Khang
    INSERT INTO chat_conversations (id, type, name, creator_id, last_message_at, created_at, updated_at)
    VALUES (2, 'GROUP', 'Bàn giao Sau bán — Tập đoàn Minh Khang', {s1}, NOW() - INTERVAL '35 minutes', NOW() - INTERVAL '12 days', NOW() - INTERVAL '35 minutes');

    INSERT INTO chat_participants (conversation_id, user_id, username, email, role, status, joined_at) VALUES
    (2, {s1}, 'sales01', 'sales01@crm.example', 'OWNER', 'ACTIVE', NOW() - INTERVAL '12 days'),
    (2, {admin_id}, 'admin', 'admin@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '12 days'),
    (2, {sp1}, 'support01', 'support01@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '12 days'),
    (2, {sp2}, 'support02', 'support02@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '12 days');

    INSERT INTO chat_messages (conversation_id, sender_id, sender_name, type, content, client_message_id, created_at) VALUES
    (2, {s1}, '{uname("sales01@crm.example")}', 'TEXT', 'Chị Hà My ơi, em gửi bàn giao khách hàng Tập đoàn Minh Khang (anh Trịnh Quốc Việt - 0912345605). Đợt 1 đã giao đủ thiết bị POS cho chi nhánh 1 và 2.', '{c2_m1}', NOW() - INTERVAL '10 days'),
    (2, {sp1}, '{uname("support01@crm.example")}', 'TEXT', 'Cảm ơn Đức nhé, bên chị đã mở Ticket #1 hỗ trợ cấu hình đồng bộ hóa đơn điện tử ở chi nhánh 2 rồi. Dự kiến xử lý xong trước 16h30 hôm nay.', '{c2_m2}', NOW() - INTERVAL '50 minutes'),
    (2, {admin_id}, '{uname("admin@crm.example")}', 'TEXT', 'Tuyệt vời, hai bộ phận phối hợp sát để giữ điểm CSAT 5 sao với khách VIP này nhé!', '{c2_m3}', NOW() - INTERVAL '35 minutes');

    -- Conv 3: Direct Admin <-> Sales01
    INSERT INTO chat_conversations (id, type, direct_key, creator_id, last_message_at, created_at, updated_at)
    VALUES (3, 'DIRECT', '{dk_admin_s1}', {s1}, NOW() - INTERVAL '40 minutes', NOW() - INTERVAL '2 days', NOW() - INTERVAL '40 minutes');

    INSERT INTO chat_participants (conversation_id, user_id, username, email, role, status, joined_at) VALUES
    (3, {admin_id}, 'admin', 'admin@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '2 days'),
    (3, {s1}, 'sales01', 'sales01@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '2 days');

    INSERT INTO chat_messages (conversation_id, sender_id, sender_name, type, content, client_message_id, created_at) VALUES
    (3, {s1}, '{uname("sales01@crm.example")}', 'TEXT', 'Anh Sơn ơi, em vừa gửi yêu cầu duyệt chiết khấu 15% cho Deal kho lạnh An Phát (680 triệu). Khách cam kết thanh toán 70% ngay khi ký hợp đồng ạ.', '{c3_m1}', NOW() - INTERVAL '45 minutes'),
    (3, {admin_id}, '{uname("admin@crm.example")}', 'TEXT', 'Ok Đức, anh thấy thông báo trên hệ thống rồi. Chiều nay anh kiểm tra lại biên lợi nhuận rồi duyệt trên mục Chiết khấu nhé.', '{c3_m2}', NOW() - INTERVAL '40 minutes');

    -- Conv 4: Direct Sales01 <-> Support01
    INSERT INTO chat_conversations (id, type, direct_key, creator_id, last_message_at, created_at, updated_at)
    VALUES (4, 'DIRECT', '{dk_s1_sp1}', {sp1}, NOW() - INTERVAL '20 minutes', NOW() - INTERVAL '3 days', NOW() - INTERVAL '20 minutes');

    INSERT INTO chat_participants (conversation_id, user_id, username, email, role, status, joined_at) VALUES
    (4, {s1}, 'sales01', 'sales01@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '3 days'),
    (4, {sp1}, 'support01', 'support01@crm.example', 'MEMBER', 'ACTIVE', NOW() - INTERVAL '3 days');

    INSERT INTO chat_messages (conversation_id, sender_id, sender_name, type, content, client_message_id, created_at) VALUES
    (4, {sp1}, '{uname("support01@crm.example")}', 'TEXT', 'Đức ơi, gửi lại giúp chị số điện thoại anh kỹ thuật bên An Phát để chị hẹn lịch hiệu chuẩn cảm biến kho lạnh (Ticket #2) nhé.', '{c4_m1}', NOW() - INTERVAL '25 minutes'),
    (4, {s1}, '{uname("sales01@crm.example")}', 'TEXT', 'Dạ chị gọi trực tiếp chị Đinh Hải Yến (0912345606) hoặc bộ phận kho An Phát ở tab Hồ sơ 360° là có đầy đủ lịch sử khảo sát hôm trước ạ!', '{c4_m2}', NOW() - INTERVAL '20 minutes');

    -- Cập nhật last_message_id & sequence cho chat_conversations
    UPDATE chat_conversations c
    SET last_message_id = (SELECT MAX(m.id) FROM chat_messages m WHERE m.conversation_id = c.id),
        last_message_at = (SELECT MAX(m.created_at) FROM chat_messages m WHERE m.conversation_id = c.id);

    SELECT setval('chat_conversations_id_seq', (SELECT COALESCE(MAX(id), 1) FROM chat_conversations));

    -- Khởi tạo presence cho các user demo
    INSERT INTO chat_user_presence (user_id, last_seen_at, updated_at) VALUES
    ({admin_id}, NOW(), NOW()),
    ({s1}, NOW(), NOW()),
    ({sp1}, NOW(), NOW()),
    ({s2}, NOW() - INTERVAL '10 minutes', NOW() - INTERVAL '10 minutes'),
    ({sp2}, NOW() - INTERVAL '15 minutes', NOW() - INTERVAL '15 minutes')
    ON CONFLICT (user_id) DO NOTHING;
    """
    run_psql_script("chat_db", chat_sql)
    print("[OK] Seeded chat_db (4 conversations, 10 messages, presence).")


if __name__ == "__main__":
    main()
