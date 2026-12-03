# Authentication contract

The application supports one company per deployment. Company setup is a one-time
operation; employees join that company with an invitation and require approval.
Separate companies must use separate databases, service deployments and JWT/internal
keys. This deployment does not provide shared-database multi-tenancy.

## Requests

`VITE_AUTH_API_BASE_URL` is the Auth origin (development: `http://localhost:8081`),
without a path suffix. All endpoints below use `/api/v1`.

| Operation | Endpoint | Payload |
| --- | --- | --- |
| Login | POST `/auth/login` | `email` (email or username), `password` |
| Register employee | POST `/auth/register/employee` | `fullName`, `email`, `password`, `confirmPassword`, `invitationCode` |
| Initialize company | POST `/setup/initialize` | Company and owner fields; recovery `bootstrapToken` when existing users are present |
| Invitation validation | GET `/invitations/validate?code=...` | No body |
| Profile | GET `/auth/me` | Bearer access token |
| Forgot password | POST `/auth/forgot-password` | `email` |
| Reset password | POST `/auth/reset-password` | `email`, `token` (OTP), `newPassword` |
| Preferences | GET/PUT `/auth/preferences` | Bearer access token; preference fields for PUT |

Login returns an `accessToken`, `username`, `role`, `status` and optional profile
metadata. The frontend validates the token and supported role before creating a
session and fetches `/auth/me` to enrich the profile. Invalid responses and network
errors cannot create a demo session. Passwords and reset tokens are never written
to browser storage by these services. Public registration does not authenticate.

New passwords must be 8–100 characters, include uppercase, lowercase, a number and
a special character, and contain no whitespace. Both frontend schemas and backend
DTO validation enforce the policy.

## Session and authorization

The current session is stored under `crm-soa.auth.backend.v1`. Logout clears the
session and pending login results cannot restore a logged-out session. Protected
API calls attach the current Bearer token; a 401 clears only the matching session,
so a late response cannot invalidate a newer login.

`VITE_API_BASE_URL` points at the gateway's `/api/v1` base. The gateway validates
JWTs, strips client-supplied identity headers and injects verified identity. Business
routes require an ACTIVE account; analytics requires ADMIN or MANAGER. Downstream
service ports are internal infrastructure and must not be exposed publicly. Auth
and chat also validate their own tokens/internal keys.

Demo shortcuts are available only when both Vite development mode and
`VITE_ENABLE_DEMO_SHORTCUTS=true` are enabled. They call the real Auth API and require
real seeded accounts; they do not provide offline authentication.

## Verification

From `frontend`:

```sh
npm ci
npm run lint
npm run build
npm run test:auth
```

`test:auth` runs isolated browser and API-contract tests with intercepted responses.
They cover current registration navigation, invitation links, login and role guards,
failed/offline authentication, malformed responses, duplicate submit prevention,
service error handling and mobile layouts. They do not prove full backend integration.
The real integration tests require the CRM services, PostgreSQL and RabbitMQ and are
run separately with `npm run test:integration` against a disposable database.
