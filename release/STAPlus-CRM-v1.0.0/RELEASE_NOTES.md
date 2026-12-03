# STAPlus CRM Release Notes — v1.0.0

- **Application Version:** `1.0.0`
- **AI Model Version:** `lead-scoring-v1` (LogisticRegression + Sigmoid Calibration + SHAP, CPU-only)
- **Demo Dataset Version:** `demo-v1.0.0` (versioned, PostgreSQL-tracked, idempotent & resumable)
- **Container Images (12 custom + 2 official):**
  - `ghcr.io/anhson1207/staplus-frontend:1.0.0`
  - `ghcr.io/anhson1207/staplus-api-gateway:1.0.0`
  - `ghcr.io/anhson1207/staplus-auth-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-lead-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-customer-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-sales-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-support-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-chat-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-notification-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-analytics-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-ai-service:1.0.0`
  - `ghcr.io/anhson1207/staplus-demo-seeder:1.0.0`
  - `postgres:16.6-alpine`
  - `rabbitmq:3.13.7-management-alpine`
