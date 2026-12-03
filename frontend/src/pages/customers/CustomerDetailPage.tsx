import { Alert, CircularProgress, Tab, Tabs } from "@mui/material";
import { Activity, ArrowLeft, BadgeDollarSign, BriefcaseBusiness, Clock, Pencil, TicketCheck, Trash2 } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import ConfirmDialog from "../../components/common/ConfirmDialog";
import StatusChip from "../../components/common/StatusChip";
import CustomerActivities from "../../components/customers/CustomerActivities";
import CustomerDeals from "../../components/customers/CustomerDeals";
import CustomerOverview from "../../components/customers/CustomerOverview";
import CustomerTickets from "../../components/customers/CustomerTickets";
import { customerService, getCustomerErrorMessage } from "../../services/customerService";
import { dealService } from "../../services/dealService";
import { ticketService } from "../../services/ticketService";
import type { Customer } from "../../types/customer";
import type { ActivityType, CustomerActivity, CustomerDeal, CustomerTicket } from "../../types/customer360";

const TAB_LABELS = ["Tổng quan", "Cơ hội (Deal)", "Hoạt động", "Ticket hỗ trợ"] as const;
const currencyFormatter = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });

interface SummaryCardProps {
    label: string;
    value: string | number;
    icon: LucideIcon;
    onClick?: () => void;
    active?: boolean;
}

function SummaryCard({ label, value, icon: Icon, onClick, active = false }: SummaryCardProps) {
    return (
        <button
            type="button"
            onClick={onClick}
            className={`crm-kpi text-left transition ${onClick ? "cursor-pointer hover:border-(--crm-primary)" : ""} ${active ? "border-(--crm-primary) ring-1 ring-(--crm-primary)/30" : ""}`}
        >
            <div className="flex items-start justify-between gap-3">
                <div>
                    <p className="crm-kpi__label">{label}</p>
                    <p className="crm-kpi__value">{value}</p>
                </div>
                <div className="crm-kpi__icon"><Icon size={19} /></div>
            </div>
        </button>
    );
}

export default function CustomerDetailPage() {
    const navigate = useNavigate();
    const { id } = useParams();
    const customerId = Number(id);
    const [customer, setCustomer] = useState<Customer | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [activeTab, setActiveTab] = useState(0);
    const [confirmDelete, setConfirmDelete] = useState(false);
    const [deleting, setDeleting] = useState(false);
    const [deals, setDeals] = useState<CustomerDeal[]>([]);
    const [activities, setActivities] = useState<CustomerActivity[]>([]);
    const [tickets, setTickets] = useState<CustomerTicket[]>([]);
    const totalDealValue = deals.reduce((total, deal) => total + deal.value, 0);
    const openTickets = tickets.filter((ticket) => ticket.status === "OPEN").length;

    useEffect(() => {
        let active = true;

        const loadCustomer = async () => {
            if (!Number.isInteger(customerId) || customerId <= 0) {
                setError("Mã khách hàng không hợp lệ.");
                setLoading(false);
                return;
            }

            try {
                const data = await customerService.getCustomerById(customerId);
                if (!active) return;
                setCustomer(data);

                const [dealsResult, activitiesResult, ticketsResult] = await Promise.allSettled([
                    dealService.getDealsByCustomerId(customerId),
                    customerService.getCustomerActivities(customerId),
                    ticketService.getTicketsByCustomerId(customerId),
                ]);

                if (!active) return;

                if (dealsResult.status === "fulfilled") {
                    setDeals(
                        dealsResult.value.map((d) => ({
                            id: d.id,
                            customerId: d.customerId || customerId,
                            name: d.name,
                            value: d.value,
                            stage: d.stage,
                            expectedCloseDate: d.expectedCloseDate,
                        })),
                    );
                }

                if (activitiesResult.status === "fulfilled") {
                    setActivities(activitiesResult.value);
                }

                if (ticketsResult.status === "fulfilled") {
                    setTickets(
                        ticketsResult.value.map((t) => ({
                            id: t.id,
                            customerId: t.customerId || customerId,
                            subject: t.subject,
                            priority: t.priority,
                            status: t.status,
                            createdAt: t.createdAt,
                        })),
                    );
                }
            } catch (loadError) {
                if (active) setError(getCustomerErrorMessage(loadError));
            } finally {
                if (active) setLoading(false);
            }
        };

        void loadCustomer();
        return () => { active = false; };
    }, [customerId]);

    const handleCreateActivity = async (payload: { type: ActivityType; title: string; description?: string }) => {
        const created = await customerService.createCustomerActivity(customerId, payload);
        setActivities((prev) => [created, ...prev]);
    };

    const handleDeleteActivity = async (activityId: number) => {
        await customerService.deleteCustomerActivity(customerId, activityId);
        setActivities((prev) => prev.filter((item) => item.id !== activityId));
    };

    const handleDelete = async () => {
        setDeleting(true);
        try {
            await customerService.deleteCustomer(customerId);
            navigate("/customers", { replace: true });
        } catch (deleteError) {
            setError(getCustomerErrorMessage(deleteError));
            setConfirmDelete(false);
        } finally {
            setDeleting(false);
        }
    };

    if (loading) return <div className="flex min-h-72 items-center justify-center"><CircularProgress /></div>;

    if (error || !customer) {
        return (
            <Alert severity="error" action={<button type="button" className="font-medium" onClick={() => navigate("/customers")}>Về danh sách</button>}>
                {error || "Không tìm thấy khách hàng."}
            </Alert>
        );
    }

    return (
        <div className="max-w-5xl">
            <div className="mb-5">
                <button type="button" onClick={() => navigate("/customers")} className="flex items-center gap-2 text-sm text-(--crm-text-secondary) hover:text-(--crm-heading)">
                    <ArrowLeft size={17} /> Quay lại
                </button>
            </div>

            <div className="crm-page-header crm-customer-heading">
                <div>
                    <h1 className="crm-page-title">{customer.name}</h1>
                    <p className="mt-1 text-sm font-medium text-(--crm-text-secondary)">{customer.company}</p>
                    <div className="mt-3 flex flex-wrap items-center gap-3">
                        <StatusChip status={customer.status} />
                        <span className="text-sm text-(--crm-text-secondary)">Owner: <span className="font-medium text-(--crm-text)">{customer.ownerName || "—"}</span></span>
                    </div>
                </div>
                <div className="flex flex-wrap gap-2">
                    <button
                        type="button"
                        onClick={() => navigate(`/reminders/new?entityType=CUSTOMER&entityId=${customerId}`)}
                        className="crm-btn crm-btn--secondary"
                    >
                        <Clock size={16} /> Đặt lịch nhắc hẹn
                    </button>
                    <button type="button" onClick={() => navigate(`/customers/${customerId}/edit`)} className="crm-btn crm-btn--secondary">
                        <Pencil size={16} /> Chỉnh sửa
                    </button>
                    <button type="button" onClick={() => setConfirmDelete(true)} className="crm-btn crm-btn--secondary crm-danger-action">
                        <Trash2 size={16} /> Xóa
                    </button>
                </div>
            </div>

            <div className="crm-kpi-grid mb-5">
                <SummaryCard label="Tổng số Deal" value={deals.length} icon={BriefcaseBusiness} active={activeTab === 1} onClick={() => setActiveTab(1)} />
                <SummaryCard label="Tổng giá trị Deal" value={currencyFormatter.format(totalDealValue)} icon={BadgeDollarSign} active={activeTab === 1} onClick={() => setActiveTab(1)} />
                <SummaryCard label="Hoạt động" value={activities.length} icon={Activity} active={activeTab === 2} onClick={() => setActiveTab(2)} />
                <SummaryCard label="Ticket đang mở" value={openTickets} icon={TicketCheck} active={activeTab === 3} onClick={() => setActiveTab(3)} />
            </div>

            <div className="mb-5 overflow-hidden rounded-lg border border-(--crm-border) bg-(--crm-surface)">
                <Tabs value={activeTab} onChange={(_, value: number) => setActiveTab(value)} variant="scrollable" scrollButtons="auto" aria-label="Thông tin liên quan của khách hàng">
                    {TAB_LABELS.map((label) => <Tab key={label} label={label} />)}
                </Tabs>
            </div>

            {activeTab === 0 && <CustomerOverview customer={customer} />}
            {activeTab === 1 && <CustomerDeals deals={deals} customerId={customerId} />}
            {activeTab === 2 && (
                <CustomerActivities
                    activities={activities}
                    onCreate={handleCreateActivity}
                    onDelete={handleDeleteActivity}
                />
            )}
            {activeTab === 3 && <CustomerTickets tickets={tickets} customerId={customerId} />}

            <ConfirmDialog
                open={confirmDelete}
                title="Xóa khách hàng?"
                description={`Khách hàng “${customer.name}” sẽ bị xóa vĩnh viễn. Bạn có chắc chắn?`}
                loading={deleting}
                onClose={() => setConfirmDelete(false)}
                onConfirm={handleDelete}
            />
        </div>
    );
}
