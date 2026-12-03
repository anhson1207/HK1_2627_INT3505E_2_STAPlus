import { lazy, Suspense } from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";

import ProtectedRoute from "./ProtectedRoute";
import PublicOnlyRoute from "./PublicOnlyRoute";
import RoleGuard from "../components/auth/RoleGuard";
import { rolesWithPermission } from "../config/rolePermissions";

const MainLayout = lazy(() => import("../layouts/MainLayout"));
const LeadListPage = lazy(() => import("../pages/leads/LeadListPage"));
const LeadCreatePage = lazy(() => import("../pages/leads/LeadCreatePage"));
const LeadDetailPage = lazy(() => import("../pages/leads/LeadDetailPage"));
const LeadEditPage = lazy(() => import("../pages/leads/LeadEditPage"));
const CustomerListPage = lazy(() => import("../pages/customers/CustomerListPage"));
const CustomerCreatePage = lazy(() => import("../pages/customers/CustomerCreatePage"));
const CustomerDetailPage = lazy(() => import("../pages/customers/CustomerDetailPage"));
const CustomerEditPage = lazy(() => import("../pages/customers/CustomerEditPage"));
const LoginPage = lazy(() => import("../pages/auth/LoginPage"));
const RegisterChoicePage = lazy(() => import("../pages/auth/RegisterChoicePage"));
const DealListPage = lazy(() => import("../pages/deals/DealListPage"));
const DealCreatePage = lazy(() => import("../pages/deals/DealCreatePage"));
const DealDetailPage = lazy(() => import("../pages/deals/DealDetailPage"));
const DealEditPage = lazy(() => import("../pages/deals/DealEditPage"));
const DealKanbanPage = lazy(() => import("../pages/deals/DealKanbanPage"));
const TicketListPage = lazy(() => import("../pages/tickets/TicketListPage"));
const TicketCreatePage = lazy(() => import("../pages/tickets/TicketCreatePage"));
const TicketDetailPage = lazy(() => import("../pages/tickets/TicketDetailPage"));
const TicketEditPage = lazy(() => import("../pages/tickets/TicketEditPage"));
const DashboardPage = lazy(() => import("../pages/dashboard/DashboardPage"));
const AnalyticsPage = lazy(() => import("../pages/analytics/AnalyticsPage"));
const SupportDashboardPage = lazy(() => import("../pages/support/SupportDashboardPage"));
const UserManagementPage = lazy(() => import("../pages/settings/UserManagementPage"));
const AuditLogPage = lazy(() => import("../pages/settings/AuditLogPage"));
const ForgotPasswordPage = lazy(() => import("../pages/auth/ForgotPasswordPage"));
const ResetPasswordPage = lazy(() => import("../pages/auth/ResetPasswordPage"));
const VerifyEmailPendingPage = lazy(() => import("../pages/auth/VerifyEmailPendingPage"));
const VerifyEmailSuccessPage = lazy(() => import("../pages/auth/VerifyEmailSuccessPage"));
const ProfilePage = lazy(() => import("../pages/settings/ProfilePage"));
const SettingsPage = lazy(() => import("../pages/settings/SettingsPage"));
const SecuritySettingsPage = lazy(() => import("../pages/settings/SecuritySettingsPage"));
const NotificationSettingsPage = lazy(() => import("../pages/settings/NotificationSettingsPage"));
const AppearanceSettingsPage = lazy(() => import("../pages/settings/AppearanceSettingsPage"));
const GeneralSettingsPage = lazy(() => import("../pages/settings/GeneralSettingsPage"));
const ChatPage = lazy(() => import("../pages/chat/ChatPage"));
const NotificationPage = lazy(() => import("../pages/notifications/NotificationPage"));
const CompanySetupPage = lazy(() => import("../pages/auth/CompanySetupPage"));
const EmployeeJoinPage = lazy(() => import("../pages/auth/EmployeeJoinPage"));
const PendingApprovalPage = lazy(() => import("../pages/auth/PendingApprovalPage"));
const WelcomePage = lazy(() => import("../pages/auth/WelcomePage"));
const ReminderListPage = lazy(() => import("../pages/reminders/ReminderListPage"));
const ReminderCreatePage = lazy(() => import("../pages/reminders/ReminderCreatePage"));
const ReminderEditPage = lazy(() => import("../pages/reminders/ReminderEditPage"));
const CompanySettingsPage = lazy(() => import("../pages/settings/CompanySettingsPage"));
const CompanyInvitationsPage = lazy(() => import("../pages/settings/CompanyInvitationsPage"));

function LegacyJoinRedirect() {
    const { search } = useLocation();
    return <Navigate to={`/register/employee${search}`} replace />;
}

export default function AppRoutes() {
    return (
        <Suspense fallback={<div role="status" className="p-6">Đang tải…</div>}>
        <Routes>
                
                <Route element={<PublicOnlyRoute />}>
                    <Route path="/" element={<WelcomePage />} />
                    <Route path="/welcome" element={<Navigate to="/" replace />} />
                    <Route path="/get-started" element={<Navigate to="/" replace />} />
                    <Route path="/login" element={<LoginPage />} />
                    <Route path="/register" element={<RegisterChoicePage />} />
                    <Route path="/register/company" element={<CompanySetupPage />} />
                    <Route path="/register/employee" element={<EmployeeJoinPage />} />
                    <Route path="/setup" element={<Navigate to="/register/company" replace />} />
                    <Route path="/join" element={<LegacyJoinRedirect />} />
                    <Route path="/verify-email-pending" element={<VerifyEmailPendingPage />} />
                    <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                    <Route path="/reset-password" element={<ResetPasswordPage />} />
                    <Route path="/verify-email-success" element={<VerifyEmailSuccessPage />} />
                </Route>

                <Route element={<ProtectedRoute />}>
                    <Route path="/pending-approval" element={<PendingApprovalPage />} />

                    <Route element={<MainLayout />}>
                        {/* Settings & RBAC Center */}
                        <Route path="/settings" element={<SettingsPage />}>
                            <Route index element={<Navigate to="/settings/profile" replace />} />
                            <Route path="profile" element={<ProfilePage />} />
                            <Route path="security" element={<SecuritySettingsPage />} />
                            <Route path="notifications" element={<NotificationSettingsPage />} />
                            <Route path="appearance" element={<AppearanceSettingsPage />} />

                            {/* Admin-only Settings */}
                            <Route element={<RoleGuard allowedRoles={["ADMIN"]} fallback={<Navigate to="/settings/profile" replace />}><Outlet /></RoleGuard>}>
                                <Route path="company" element={<CompanySettingsPage />} />
                                <Route path="invitations" element={<CompanyInvitationsPage />} />
                                <Route path="join-requests" element={<Navigate to="/settings/users" replace />} />
                                <Route path="users" element={<UserManagementPage />} />
                                <Route path="audit-logs" element={<AuditLogPage />} />
                                <Route path="audit" element={<Navigate to="/settings/audit-logs" replace />} />
                                <Route path="general" element={<GeneralSettingsPage />} />
                                <Route path="roles" element={<Navigate to="/settings/users" replace />} />
                            </Route>
                        </Route>
                        <Route path="/profile" element={<Navigate to="/settings/profile" replace />} />
                        <Route path="/notifications" element={<NotificationPage />} />
                        <Route path="/reminders" element={<ReminderListPage />} />
                        <Route path="/reminders/new" element={<ReminderCreatePage />} />
                        <Route path="/reminders/:id/edit" element={<ReminderEditPage />} />
                        <Route path="/dashboard" element={<DashboardPage />} />

                        <Route element={<RoleGuard allowedRoles={rolesWithPermission("chat")} fallback={<Navigate to="/dashboard" replace />}><Outlet /></RoleGuard>}>
                            <Route path="/chat" element={<ChatPage />} />
                        </Route>

                        <Route path="/leads" element={<LeadListPage />} />
                        <Route element={<RoleGuard allowedRoles={["ADMIN", "MANAGER", "SALES"]} fallback={<Navigate to="/leads" replace />}><Outlet /></RoleGuard>}>
                            <Route path="/leads/new" element={<LeadCreatePage />} />
                        </Route>
                        <Route path="/leads/:id" element={<LeadDetailPage />} />
                        <Route path="/leads/:id/edit" element={<LeadEditPage />} />

                        <Route path="/customers" element={<CustomerListPage />} />
                        <Route path="/customers/new" element={<CustomerCreatePage />} />
                        <Route path="/customers/:id" element={<CustomerDetailPage />} />
                        <Route path="/customers/:id/edit" element={<CustomerEditPage />} />

                        <Route element={<RoleGuard allowedRoles={rolesWithPermission("analytics")} fallback={<Navigate to="/dashboard" replace />}><Outlet /></RoleGuard>}>
                            <Route path="/analytics" element={<AnalyticsPage />} />
                        </Route>

                        <Route element={<RoleGuard allowedRoles={rolesWithPermission("deals")} fallback={<Navigate to="/dashboard" replace />}><Outlet /></RoleGuard>}>
                            <Route path="/sales" element={<Navigate to="/deals" replace />} />
                            <Route path="/deals" element={<DealListPage />} />
                            <Route path="/deals/new" element={<DealCreatePage />} />
                            <Route path="/deals/kanban" element={<DealKanbanPage />} />
                            <Route path="/deals/:id" element={<DealDetailPage />} />
                            <Route path="/deals/:id/discount-requests/:approvalId" element={<DealDetailPage />} />
                            <Route path="/deals/:id/edit" element={<DealEditPage />} />
                        </Route>

                        <Route element={<RoleGuard allowedRoles={[...rolesWithPermission("tickets"), "SALES"]} fallback={<Navigate to="/dashboard" replace />}><Outlet /></RoleGuard>}>
                            <Route path="/tickets/new" element={<TicketCreatePage />} />
                        </Route>

                        <Route element={<RoleGuard allowedRoles={rolesWithPermission("tickets")} fallback={<Navigate to="/dashboard" replace />}><Outlet /></RoleGuard>}>
                            <Route path="/support" element={<SupportDashboardPage />} />
                            <Route path="/tickets" element={<TicketListPage />} />
                            <Route path="/tickets/:id" element={<TicketDetailPage />} />
                            <Route path="/tickets/:id/edit" element={<TicketEditPage />} />
                        </Route>
                    </Route>
                </Route>

                <Route
                    path="*"
                    element={<Navigate to="/" replace />}
                />
            </Routes>
        </Suspense>
    );
}
