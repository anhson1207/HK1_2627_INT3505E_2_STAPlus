# 🚀 STAPlus CRM - Nền Tảng Quản Trị Khách Hàng Đa Kênh Theo Kiến Trúc Microservices (SOA)

<p align="center">
  <img src="https://img.shields.io/badge/Architecture-Microservices%20%2F%20SOA-blue?style=for-the-badge&logo=apache" alt="SOA Architecture" />
  <img src="https://img.shields.io/badge/Backend-Spring%20Boot%204.x-brightgreen?style=for-the-badge&logo=springboot" alt="Spring Boot 4.x" />
  <img src="https://img.shields.io/badge/Frontend-React%2019%20%2B%20TypeScript-61DAFB?style=for-the-badge&logo=react" alt="React 19" />
  <img src="https://img.shields.io/badge/Database-PostgreSQL%2016-336791?style=for-the-badge&logo=postgresql" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Realtime-WebSocket%20%2F%20STOMP-orange?style=for-the-badge&logo=socketdotio" alt="WebSocket" />
  <img src="https://img.shields.io/badge/UI%20Design-Monday.com%20Inspired-ff3d57?style=for-the-badge" alt="Design System" />
</p>

---

## 📖 1. Giới Thiệu Dự Án (Project Overview)

**STAPlus CRM** là giải pháp phần mềm Quản trị Quan hệ Khách hàng (Customer Relationship Management) toàn diện được thiết kế và xây dựng theo chuẩn **Kiến trúc Hướng Dịch vụ (Service-Oriented Architecture - SOA / Microservices)**. 

Hệ thống giải quyết triệt để các bài toán phân mảnh dữ liệu, đứt gãy luồng cộng tác và thiếu kiểm soát tiến độ trong doanh nghiệp hiện đại bằng cách hợp nhất 5 giai đoạn cốt lõi của vòng đời khách hàng:
1. **Thu thập Lead đa kênh** (Form Website, Webhook MXH, Ads, Nhập file Excel).
2. **Phân bổ & Nuôi dưỡng Lead** (Phân quyền scoped cho Sales, nhắc hẹn Follow-up).
3. **Quản lý Bán hàng & Chốt Deal** (1-click Convert Lead ➔ Customer & Deal, Pipeline Kanban, Duyệt chiết khấu).
4. **Dịch vụ CSKH & Bàn giao sau bán** (Tự động kích hoạt Ticket khi Deal Won, Cam kết SLA đếm ngược, Đánh giá CSAT 5 sao).
5. **Cộng tác & Ra quyết định** (Trò chuyện nội bộ Realtime WebSocket, Dashboard theo từng vai trò, Báo cáo Phân tích Analytics).

---

## Phạm vi triển khai và kiểm tra local

Mỗi hệ thống phục vụ **một công ty**. Database ràng buộc chỉ có một Organization;
setup lại trả lỗi 409 và cập nhật đồng thời được kiểm soát bằng optimistic locking.
Nếu hệ thống đã có người dùng nhưng chưa hoàn tất setup, cần `BOOTSTRAP_TOKEN`
được cấu hình ở server. Không dùng chung database, JWT secret hoặc internal key
cho các công ty khác nhau. Chỉ công khai gateway, Auth và điểm kết nối Chat cần thiết;
các cổng nghiệp vụ còn lại phải nằm trong mạng nội bộ.

Frontend mặc định dùng API thật. Lỗi kết nối không tạo phiên đăng nhập demo, không
trả lead/thông báo giả và không báo lưu nhắc việc thành công vào localStorage.
Analytics trả lỗi 502 khi thiếu dữ liệu từ dịch vụ nghiệp vụ; không thay lỗi kết nối
bằng doanh thu bằng 0 hoặc tự tạo báo cáo mẫu. Một công ty chưa có dữ liệu hợp lệ
vẫn có thể nhận báo cáo bằng 0.

```sh
cd frontend
npm ci
npm run lint
npm run build
npm run test:auth
npm run test:ui
```

`test:auth` dùng API được giả lập trong trình duyệt, không ghi dữ liệu CRM local.
`test:integration` cần toàn bộ dịch vụ đang chạy và database dùng riêng cho kiểm thử.
Auth backend tests dùng H2 trong bộ nhớ; chạy bằng `bash ./mvnw test` trong
`backend/auth-service`. Analytics tests dùng H2 và HTTP stub, không cần RabbitMQ.
Chi tiết endpoint hiện hành nằm trong [frontend/AUTH_CONTRACT.md](frontend/AUTH_CONTRACT.md).

## 🏗️ 2. Sơ Đồ Kiến Trúc Hệ Thống (System Architecture)

Hệ thống được module hóa thành **9 Microservices độc lập**, giao tiếp thông qua **API Gateway tập trung** và cơ chế liên lạc nội bộ an toàn (JWT Stateless + Internal Service Keys):

```mermaid
flowchart TD
    subgraph ClientLayer["🖥️ Frontend Client Layer"]
        UI["React 19 + TypeScript + Vite<br/>(Tailwind CSS, Monday UI System, Zustand)"]
    end

    subgraph GatewayLayer["🚪 API Gateway Layer (:8080)"]
        GW["Spring Cloud Gateway MVC<br/>- CORS Handling & Security Proxy<br/>- Request Routing & JWT Validation"]
    end

    subgraph ServiceLayer["⚙️ Core Microservices Layer"]
        AUTH["Auth Service (:8081)<br/>JWT, RBAC, Users, Org"]
        LEAD["Lead Service (:8082)<br/>Webhooks, Round-Robin, Convert"]
        CUST["Customer Service (:8083)<br/>Hồ sơ 360°, Lịch sử tương tác"]
        SALES["Sales Service (:8084)<br/>Deal Pipeline, Kanban, Chiết khấu"]
        SUPP["Support Service (:8085)<br/>Ticket Hỗ trợ, SLA, Đánh giá CSAT"]
        CHAT["Chat Service (:8086)<br/>WebSocket/STOMP, Direct/Group Chat"]
        NOTI["Notification Service (:8087)<br/>Thông báo, Lịch hẹn Reminders"]
        ANLY["Analytics Service (:8088)<br/>Báo cáo Doanh thu, Phễu, KPI"]
    end

    subgraph DatabaseLayer["🗄️ Persistence Layer"]
        DB_CRM[("PostgreSQL: crm_db<br/>(Auth, Lead, Customer)")]
        DB_SALES[("PostgreSQL: sales_db<br/>(Deals, Support, Noti, Analytics)")]
        DB_CHAT[("PostgreSQL: chat_db<br/>(Messages, Media, Presence)")]
    end

    UI -->|HTTP / RESTful| GW
    UI <-->|WebSocket / WSS| CHAT

    GW -->|/api/v1/auth, /api/v1/users| AUTH
    GW -->|/api/v1/leads| LEAD
    GW -->|/api/v1/customers| CUST
    GW -->|/deals, /api/v1/deals| SALES
    GW -->|/tickets, /api/v1/tickets| SUPP
    GW -->|/api/v1/chat| CHAT
    GW -->|/api/v1/reminders, /notifications| NOTI
    GW -->|/api/v1/analytics| ANLY

    AUTH --> DB_CRM
    LEAD --> DB_CRM
    CUST --> DB_CRM
    SALES --> DB_SALES
    SUPP --> DB_SALES
    NOTI --> DB_SALES
    ANLY --> DB_SALES
    CHAT --> DB_CHAT
```

---

## 🔄 3. Sơ Đồ Luồng Vận Hành Toàn Diện (Operational Flowchart)

STAPlus CRM vận hành khép kín qua 5 giai đoạn liên kết chặt chẽ:

```mermaid
flowchart LR
    subgraph S1["1. TIẾP NHẬN LEAD"]
        W[Webhook Form/Ads] --> L[Lead Service]
        E[Import Excel/CSV] --> L
        M[Tạo Lead thủ công] --> L
    end

    subgraph S2["2. PHÂN BỔ & NUÔI DƯỠNG"]
        L -->|Tự động / Chỉ định| S[Sales phụ trách]
        S --> C[Gọi điện / Gửi Email]
        S --> R[Đặt lịch nhắc hẹn]
    end

    subgraph S3["3. CHUYỂN ĐỔI & BÁN HÀNG"]
        S -->|1-Click Convert| CD[Khách hàng & Deal mới]
        CD --> P[Pipeline Kanban]
        P --> D{Duyệt chiết khấu?}
        D -->|Manager duyệt| WN[Chốt Deal - WON]
    end

    subgraph S4["4. HẬU MÃI & BÀN GIAO"]
        WN -->|Tự động kích hoạt| HO[Banner Bàn giao Sau bán]
        HO -->|Tạo Ticket CSKH| TK[Ticket Support]
        HO -->|Mở Chat nội bộ| CH[Trao đổi Sales & CSKH]
        TK --> SLA[Giám sát tiến độ SLA]
        SLA --> CSAT[Đóng Ticket & CSAT 5★]
    end

    subgraph S5["5. QUẢN TRỊ & BÁO CÁO"]
        WN --> AN[Doanh thu Analytics]
        TK --> AN
        AN --> DB[Dashboard Điều hành]
    end
```

---

## 👥 4. Phân Quyền Vai Trò & Giao Diện Chuyên Biệt (Role-Based Workspaces)

Khác với các CRM thông thường hiển thị chung một màn hình cho mọi người dùng, STAPlus CRM xây dựng **không gian làm việc chuyên biệt (Tailored Workspaces)** được bảo vệ nhiều tầng từ Backend đến RouteGuard:

| Tiêu chí | 👑 Quản trị viên (Admin) / Quản lý (Manager) | 💼 Nhân viên Kinh doanh (Sales) | 🎧 Nhân viên Hỗ trợ (Support) |
| :--- | :--- | :--- | :--- |
| **Giao diện Trang chủ (`/dashboard`)** | **Tổng quan Doanh nghiệp**: Báo cáo doanh thu toàn công ty, phễu chuyển đổi, xếp hạng Sales, top khách hàng VIP, cảnh báo tồn đọng. | **Bàn làm việc Sales**: Chỉ hiển thị khách hàng phụ trách, lead đang chăm sóc, deal cá nhân, doanh số Won thực thu, lịch nhắc việc hôm nay. | **Bàn làm việc CSKH**: Hàng đợi ticket cần xử lý, ticket khẩn cấp, khách hàng đã & đang hỗ trợ, tỷ lệ hoàn thành SLA, điểm CSAT. |
| **Phạm vi dữ liệu Khách hàng & Lead** | Xem toàn bộ dữ liệu tổ chức; có quyền phân bổ, import excel, cấu hình webhook. | Chỉ xem Lead & Khách hàng được phân công cho chính tài khoản cá nhân. | Chỉ tra cứu khách hàng có phát sinh yêu cầu hỗ trợ hoặc cần phối hợp. |
| **Tính năng Thêm Lead** | Đầy đủ nút: *Phân bổ tự động*, *Kênh thu thập*, *Nhập Excel/CSV*, *+ Thêm Lead*. | Chỉ có nút **`+ Thêm Lead`** (Lead tạo ra tự động gán cho chính Sales phụ trách, không được phân bổ chéo). | Không có quyền tác nghiệp Lead. |
| **Quyền truy cập Phân tích (`/analytics`)** | Toàn quyền xem báo cáo phân tích chiến lược doanh nghiệp. | **Ẩn hoàn toàn** khỏi Sidebar và chặn truy cập bằng `RoleGuard`. | **Ẩn hoàn toàn** khỏi Sidebar và chặn truy cập bằng `RoleGuard`. |
| **Tác nghiệp Bán hàng & Chốt Deal** | Phê duyệt yêu cầu giảm giá / chiết khấu từ Sales. | Tạo deal, kéo thả Kanban, xin duyệt chiết khấu, chốt deal Won. | Nhận bàn giao kỹ thuật/dịch vụ khi Deal chuyển sang trạng thái Won. |
| **Tác nghiệp CSKH & CSAT** | Theo dõi tỷ lệ vi phạm SLA và điểm đánh giá CSAT trung bình. | Xem được ticket liên quan của khách hàng trong hồ sơ Customer 360°. | Tiếp nhận ticket, cập nhật trạng thái, đếm ngược SLA, thu thập khảo sát CSAT. |

---

## 🛠️ 5. Công Nghệ & Kỹ Thuật Nổi Bật (Tech Stack & Highlights)

### Backend (Microservices)
- **Framework**: Java 21, Spring Boot 4.x, Spring Cloud Gateway MVC.
- **Bảo mật**: Spring Security, JWT (Access Token + Refresh Token cơ chế xoay vòng), BCrypt Password Hashing, RBAC Filter.
- **Giao tiếp Realtime**: WebSocket với giao thức STOMP, cơ chế Chat Presence (Online/Offline tracking).
- **Cơ sở dữ liệu**: PostgreSQL với kiến trúc Database-per-Service (3 databases tách biệt: `crm_db`, `sales_db`, `chat_db`), kết hợp Spring Data JPA & Hibernate.
- **Tính năng nổi bật**:
  - Webhook Receiver tự động chuẩn hóa Lead từ nhiều nguồn (Website, Facebook, Zalo, Google Ads).
  - Thuật toán phân bổ Lead tự động (Round-robin cân bằng tải công việc).
  - Quy trình 1-click Convert Lead thành Khách hàng & Cơ hội kinh doanh.
  - Tính năng đếm ngược hạn chót SLA và cảnh báo quá hạn cho đội ngũ Support.
  - Khảo sát độ hài lòng khách hàng CSAT (1 - 5 sao) lưu trữ bền vững.

### Frontend (Modern SPA)
- **Core**: React 19, TypeScript, Vite Bundler.
- **Thiết kế & Giao diện**: 
  - Hệ thống Design System lấy cảm hứng từ **Monday.com CRM** (`monday-inspired-crm.css`).
  - Hỗ trợ đầy đủ **Chế độ Sáng / Tối (Dark / Light Mode)** linh hoạt theo người dùng.
  - Trang Đăng ký / Đăng nhập luôn giữ chuẩn mực Light Mode chuyên nghiệp.
- **Quản lý Trạng thái (State Management)**: Zustand (chia nhỏ `authStore`, `chatStore`, `themeStore`, `settingsStore`).
- **Thư viện Giao diện**: Tailwind CSS v4, Material-UI (MUI components), Lucide Icons.
- **Kiểm thử Tự động E2E**: Playwright Test Suite kiểm thử luồng thực tế và xuất hình ảnh bằng chứng nghiệm thu.

---

## 🚀 6. Hướng Dẫn Cài Đặt & Khởi Chạy (Quick Start)

### Yêu cầu tiên quyết
- **JDK 21** trở lên.
- **Node.js 20.19+ hoặc 22.12+** & **npm**.
- **PostgreSQL** đang chạy trên cổng mặc định `5432`.
- **RabbitMQ** đang chạy trên cổng `5672` cho Sales, Support, Notification và Analytics.

---

### Bước 1: Chuẩn bị Cơ sở dữ liệu (PostgreSQL)
Tạo 3 database trong PostgreSQL:
```sql
CREATE DATABASE crm_db;
CREATE DATABASE sales_db;
CREATE DATABASE chat_db;
```

### Bước 2: Cấu hình biến môi trường

```bash
cp backend/development.env.example backend/.env.local
```

Thay các giá trị `replace-with-...` trong file local bằng cấu hình của bạn.
File `.env.local` được Git bỏ qua. Mỗi công ty dùng một bộ database và secret riêng.
Không dùng một `DB_URL` chung cho cả 9 service: Auth/Lead/Customer dùng `crm_db`,
Chat dùng `chat_db`, Sales/Support/Notification/Analytics dùng `sales_db`.

### Bước 3: Khởi động Backend Microservices

Mở terminal riêng cho mỗi service. Ví dụ với Auth:

```bash
cd backend/auth-service
set -a
source ../.env.local
set +a
bash ./mvnw spring-boot:run
```

Lặp lại cho `api-gateway`, `lead-service`, `customer-service`, `sales-service`,
`support-service`, `chat-service`, `notification-service` và `analytics-service`.
Maven Wrapper được lưu theo từng service; không cần cài `mvn` toàn cục.
Các cổng tương ứng được liệt kê trong sơ đồ ở trên. Script `start-backend.sh` và
`status.sh` nếu có trong workspace là tiện ích local, không được theo dõi trong Git.

### Bước 4: Khởi động Frontend
Mở một terminal mới:
```bash
cd frontend
npm install
npm run dev
```

Truy cập ứng dụng tại: 👉 **`http://localhost:5173`**

---

## 🔑 7. Tài Khoản Trải Nghiệm Mẫu (Demo Accounts)

Các tài khoản sau chỉ dùng khi backend đã tạo đúng tài khoản demo. Admin được tạo
theo `ADMIN_*` khi chưa tồn tại; Sales/Support cần bật `app.demo-users.enabled`.
Mật khẩu thực tế có thể khác nếu đã cấu hình hoặc thay đổi. Frontend không đăng nhập
offline và không tự tạo các tài khoản này.

| Vai trò | Tên đăng nhập (Username) | Mật khẩu (Password) | Chức năng trải nghiệm chính |
| :--- | :--- | :--- | :--- |
| **Quản trị viên (Admin)** | `admin` | `Admin@123456` | Dashboard toàn công ty, Phân tích doanh thu, Duyệt chiết khấu, Phân bổ Lead, Quản lý người dùng. |
| **Nhân viên Kinh doanh (Sales)** | `sales` | `Sales@123456` | Bàn làm việc Sales, Lead/Khách hàng cá nhân, Tạo deal, Kéo thả Kanban, Chốt deal Won, Bàn giao sau bán. |
| **Nhân viên CSKH (Support)** | `support` | `Support@123456` | Bàn làm việc CSKH, Tiếp nhận Ticket hỗ trợ, Cảnh báo hạn chót SLA, Khảo sát độ hài lòng CSAT 5 sao. |

---

## 📁 8. Cấu Trúc Thư Mục Dự Án (Project Structure)

```text
CRM-SOA/
├── backend/
│   ├── api-gateway/          # Cổng API Gateway định tuyến tập trung (:8080)
│   ├── auth-service/         # Dịch vụ Xác thực & Quản lý Người dùng (:8081)
│   ├── lead-service/         # Dịch vụ Thu thập, Phân bổ & Chuyển đổi Lead (:8082)
│   ├── customer-service/     # Dịch vụ Quản lý Khách hàng & Hồ sơ 360° (:8083)
│   ├── sales-service/        # Dịch vụ Quản lý Cơ hội & Pipeline Bán hàng (:8084)
│   ├── support-service/      # Dịch vụ Ticket Hỗ trợ, SLA & Đánh giá CSAT (:8085)
│   ├── chat-service/         # Dịch vụ Trò chuyện nội bộ WebSocket (:8086)
│   ├── notification-service/ # Dịch vụ Thông báo & Lịch nhắc hẹn (:8087)
│   └── analytics-service/    # Dịch vụ Báo cáo & Phân tích Doanh thu (:8088)
├── frontend/
│   ├── src/
│   │   ├── components/       # Các UI Component theo module (Dashboard, Leads, Deals...)
│   │   │   └── dashboard/    # Giao diện Trang chủ riêng cho Admin, Sales, Support
│   │   ├── pages/            # Màn hình chức năng (Auth, Leads, Customers, Deals, Chat...)
│   │   ├── routes/           # Hệ thống định tuyến & RoleGuard bảo vệ theo vai trò
│   │   ├── services/         # Tầng kết nối API Axios tới từng Microservice
│   │   ├── stores/           # Quản lý Global State bằng Zustand
│   │   └── styles/           # Design System Monday.com CRM
│   └── package.json
└── README.md                 # Tài liệu hướng dẫn tổng quan dự án
```

---

## 🔮 9. Định Hướng Phát Triển Tiếp Theo (Future Roadmap)

- 🤖 **Tích hợp Trí tuệ Nhân tạo (AI Engine)**:
  - Dự đoán khả năng chốt Deal thành công dựa trên lịch sử tương tác (Deal Scoring).
  - Gợi ý sản phẩm phù hợp cho từng tệp khách hàng (Recommendation System).
  - Trợ lý ảo AI tóm tắt nội dung cuộc gọi/email và tự động tạo Ticket hỗ trợ.
- 📱 **Hỗ trợ Đa nền tảng**: Xây dựng phiên bản Mobile App (React Native / Flutter) dành riêng cho nhân viên Sales thị trường.
- 💬 **Tích hợp Đa kênh mở rộng**: Kết nối trực tiếp Zalo ZNS, SMS Brandname, và tổng đài VoIP ảo (Call Center).

---

## 🐳 Triển khai Toàn bộ Hệ thống bằng Docker (Windows / macOS / Linux)

STAPlus CRM đã được Docker hóa hoàn chỉnh gồm **13 container** (React/Nginx Frontend, API Gateway, 8 Java Spring Boot Microservices, Python FastAPI AI Lead Scoring Service, PostgreSQL 16 và RabbitMQ 3.13). Máy đích **chỉ cần cài Docker** — không cần cài Java, Maven, Node.js, Python, PostgreSQL hay RabbitMQ.

### Yêu cầu tối thiểu
- **Phần mềm:** Docker Engine ≥ 24 + Docker Compose v2 (Docker Desktop trên Windows/macOS, hoặc Docker Engine + `docker-compose-plugin` trên Linux).
- **Phần cứng:** CPU ≥ 4 nhân, RAM ≥ 8 GB (khuyến nghị 12–16 GB khi build lần đầu), dung lượng trống ≥ 10 GB.

### Cài đặt Docker nhanh
- **Windows:** Cài [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/) (bật WSL2 backend + Linux containers).
- **macOS (Apple Silicon / Intel):** Cài Docker Desktop for Mac hoặc OrbStack.
- **Linux (Ubuntu/Debian):** `curl -fsSL https://get.docker.com | sh` và thêm user vào nhóm `docker`.

### Bước 1 — Khởi tạo cấu hình môi trường (`.env`)
Tự động sinh khóa bí mật mạnh (`JWT_SECRET`, `INTERNAL_SERVICE_KEY`, `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`) từ [`.env.example`](.env.example):

- **macOS / Linux:**
  ```bash
  ./scripts/bootstrap.sh          # Môi trường sạch (Normal)
  ./scripts/bootstrap.sh --demo   # Hoặc môi trường Demo (kèm mật khẩu demo)
  ```
- **Windows PowerShell:**
  ```powershell
  .\scripts\bootstrap.ps1         # Môi trường sạch (Normal)
  .\scripts\bootstrap.ps1 -Demo   # Hoặc môi trường Demo
  ```

### Bước 2 — Khởi động hệ thống (Phương án A: Source Distribution)

- **Môi trường sạch (Normal — không tự seed dữ liệu mẫu):**
  ```bash
  docker compose up -d --build
  ```
- **Môi trường Demo (tự khởi tạo Công ty Thương mại CRM, 21 tài khoản, 200 Lead, 100 Customer, 80 Deal, 100 Ticket, 60 lịch chăm sóc, 100 thông báo, 35 hội thoại & 500 tin nhắn — chạy nhiều lần không trùng dữ liệu):**
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
  ```

### Bước 3 — Truy cập & Quản lý vận hành
| Thành phần | URL truy cập | Ghi chú |
|---|---|---|
| **Frontend Web (Nginx Same-Origin)** | `http://localhost` (hoặc `http://localhost:${FRONTEND_PORT}`) | Tự proxy `/api/`, `/deals`, `/tickets` và WebSocket `/ws/chat` |
| **API Gateway** | `http://localhost:8080` | Dùng cho Postman ([`STAPlus_AI_Postman_Collection.json`](STAPlus_AI_Postman_Collection.json)) |
| **Đặc tả OpenAPI (AI Service)** | [`docs/ai/openapi-ai.yaml`](docs/ai/openapi-ai.yaml) | Xem Swagger trực tiếp qua container `ai-service` |

**Các lệnh vận hành cơ bản:**
```bash
docker compose ps                     # Kiểm tra trạng thái & healthcheck
docker compose logs -f api-gateway    # Xem log từng service
docker compose restart ai-service     # Khởi động lại 1 service
docker compose down                   # Dừng hệ thống (GIỮ NGUYÊN dữ liệu volumes)
```
> ⚠️ **Lưu ý:** Không chạy `docker compose down -v` nếu muốn giữ nguyên dữ liệu PostgreSQL, RabbitMQ và tệp đính kèm Chat.

### Backup & Restore dữ liệu (Logical Dump — tương thích đa nền tảng)
```bash
# Sao lưu toàn bộ crm_db, sales_db, chat_db + file đính kèm Chat
./scripts/backup-db.sh

# Khôi phục sang máy mới hoặc sau sự cố
./scripts/restore-db.sh backups/staplus_YYYYMMDD_HHMMSS
```

### Phương án B — Phân phối qua Bản Release `v1.0.1` & GHCR (Không cần Source Code)
1. Build multi-platform (`linux/amd64,linux/arm64`) bằng Docker Buildx:
   ```bash
   ./scripts/build-release-images.sh --tag 1.0.1 --platforms "linux/amd64,linux/arm64"
   # Chỉ thêm --push khi đã đăng nhập GHCR và được cấp quyền phát hành
   ```
2. Đóng gói bộ bàn giao độc lập (`release/STAPlus-CRM-v1.0.1.zip`, kèm SHA-256 checksums, script local & cloud deploy; bản `v1.0.0` vẫn được giữ để rollback):
   ```bash
   ./scripts/package-release.sh --version 1.0.1
   ```
3. Trên máy đích (không cần source code, không cần build):
   - **macOS / Linux:** `bash scripts/start.sh --demo` (hoặc `bash scripts/start.sh`)
   - **Windows PowerShell:** `.\scripts\start.ps1 -Demo` (hoặc `.\scripts\start.ps1`)
   - Hoặc dùng Compose trực tiếp:
     ```bash
     docker compose -f docker-compose.release.yml pull
     docker compose -f docker-compose.release.yml -f docker-compose.release.demo.yml up -d
     ```

### Phương án C — Phân phối Offline (`docker save` / `docker load`)
```bash
# Đóng gói bản offline theo kiến trúc (arm64 hoặc amd64):
./scripts/export-offline-bundle.sh --arch arm64 --tag 1.0.1
./scripts/export-offline-bundle.sh --arch amd64 --tag 1.0.1

# Trên máy đích không có Internet (đã cài Docker):
bash scripts/import-offline-bundle.sh
bash scripts/start.sh --demo --offline
```

### Triển khai Cloud Miễn phí (Oracle Cloud Always Free ARM64 / Cloudflare Tunnel)
Xem hướng dẫn chi tiết 11 bước (không dùng VPS trả phí, không công khai mật khẩu ADMIN trong README) tại [`docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md`](docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md):
```bash
bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --init-only
bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --tls
```

### Kiểm thử môi trường sạch & Demo Seeder Idempotent (Cô lập hoàn toàn)
```bash
./scripts/verify-docker-portability.sh
```

### Tài liệu Phát hành, Bảo mật, CI/CD & Cloud Deployment (`v1.0.1`)
- **Quick Start:** [`QUICK_START.md`](QUICK_START.md) | **Phiên bản:** [`VERSION`](VERSION) & [`CHANGELOG.md`](CHANGELOG.md)
- **Hướng dẫn Deploy Cloud Miễn phí (Oracle Cloud / Cloudflare Tunnel):** [`docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md`](docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md)
- **Production & Cloud Demo Compose:** [`docker-compose.prod.yml`](docker-compose.prod.yml), [`docker-compose.cloud-demo.yml`](docker-compose.cloud-demo.yml) & [`docs/deployment/VPS_DEPLOYMENT_GUIDE.md`](docs/deployment/VPS_DEPLOYMENT_GUIDE.md)
- **Báo cáo Bảo mật Trivy (Trước/Sau `v1.0.1`) & SBOM:** [`docs/deployment/SECURITY_REPORT.md`](docs/deployment/SECURITY_REPORT.md)
- **Báo cáo Docker hóa & Tối ưu Image:** [`docs/deployment/DOCKERIZATION_REPORT.md`](docs/deployment/DOCKERIZATION_REPORT.md)
- **Hướng dẫn Phát hành & Phân phối:** [`docs/deployment/RELEASE_GUIDE.md`](docs/deployment/RELEASE_GUIDE.md)
- **Báo cáo Kiểm thử Môi trường sạch & Regression:** [`docs/deployment/PORTABILITY_TEST_REPORT.md`](docs/deployment/PORTABILITY_TEST_REPORT.md)
- **Hướng dẫn CI/CD GitHub Actions & GHCR:** [`docs/deployment/CI_CD_GUIDE.md`](docs/deployment/CI_CD_GUIDE.md)

---

<p align="center">
  <b>STAPlus CRM</b> • <i>Kiến tạo giá trị vững bền cho doanh nghiệp qua từng điểm chạm khách hàng.</i><br/>
  © 2026 STAPlus CRM Team. All rights reserved.
</p>
