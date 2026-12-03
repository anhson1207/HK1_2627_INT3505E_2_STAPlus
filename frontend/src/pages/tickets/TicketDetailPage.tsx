import { Alert, CircularProgress, MenuItem, Snackbar, TextField } from "@mui/material";
import { ArrowLeft, CalendarDays, Clock3, FileText, HeartHandshake, MessageSquare, Pencil, Star, Trash2, UserRound, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

import ConfirmDialog from "../../components/common/ConfirmDialog";
import TicketPriorityBadge from "../../components/tickets/TicketPriorityBadge";
import TicketStatusBadge from "../../components/tickets/TicketStatusBadge";
import { getTicketErrorMessage, ticketService, type SupportAgentOption } from "../../services/ticketService";
import { useAuthStore } from "../../stores/authStore";
import type { Ticket, TicketStatus } from "../../types/ticket";
import { TICKET_STATUS_OPTIONS } from "../../utils/ticketOptions";

const dateTimeFormatter = new Intl.DateTimeFormat("vi-VN", { dateStyle: "long", timeStyle: "short" });

export default function TicketDetailPage() {
    const navigate = useNavigate();
    const location = useLocation();
    const { id } = useParams();
    const ticketId = Number(id);
    const user = useAuthStore((state) => state.user);
    const canAssign = user?.role === "ADMIN" || user?.role === "MANAGER";

    const [ticket, setTicket] = useState<Ticket | null>(null);
    const [supportAgents, setSupportAgents] = useState<SupportAgentOption[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [message, setMessage] = useState(() => (location.state as { message?: string } | null)?.message ?? "");
    const [updating, setUpdating] = useState<"status" | "assign" | null>(null);
    const [confirmDelete, setConfirmDelete] = useState(false);
    const [deleting, setDeleting] = useState(false);
    const [satisfaction, setSatisfaction] = useState<number | null>(() => {
        const stored = localStorage.getItem(`crm-soa.ticket-csat.${ticketId}`);
        return stored ? Number(stored) : null;
    });

    useEffect(() => {
        let active = true;
        const loadTicket = async () => {
            if (!Number.isInteger(ticketId) || ticketId <= 0) { setError("Mã Ticket không hợp lệ."); setLoading(false); return; }
            try { const data = await ticketService.getTicketById(ticketId); if (active) setTicket(data); }
            catch (loadError) { if (active) setError(getTicketErrorMessage(loadError)); }
            finally { if (active) setLoading(false); }
        };
        void loadTicket();
        return () => { active = false; };
    }, [ticketId]);

    useEffect(() => {
        if (!canAssign) return;
        let active = true;
        ticketService.getSupportAgents()
            .then((agents) => { if (active) setSupportAgents(agents); })
            .catch(() => { /* ignore */ });
        return () => { active = false; };
    }, [canAssign]);

    const handleStatusChange = async (status: TicketStatus) => {
        setUpdating("status"); setError("");
        try { const updated = await ticketService.updateTicketStatus(ticketId, status); setTicket(updated); setMessage("Cập nhật trạng thái thành công"); }
        catch (updateError) { setError(getTicketErrorMessage(updateError)); }
        finally { setUpdating(null); }
    };

    const handleAssign = async (selectedSupportId: string) => {
        setUpdating("assign"); setError("");
        try {
            if (!selectedSupportId) {
                const updated = await ticketService.assignTicket(ticketId, null, "");
                setTicket(updated);
                setMessage("Đã gỡ phân công Ticket");
            } else {
                const sid = Number(selectedSupportId);
                const agent = supportAgents.find((a) => a.id === sid);
                const updated = await ticketService.assignTicket(ticketId, sid, agent?.name ?? "");
                setTicket(updated);
                setMessage(`Đã phân công Ticket cho ${agent?.name ?? `Support #${sid}`}`);
            }
        }
        catch (assignError) { setError(getTicketErrorMessage(assignError)); }
        finally { setUpdating(null); }
    };

    const handleDelete = async () => {
        setDeleting(true);
        try { await ticketService.deleteTicket(ticketId); navigate("/tickets", { replace: true, state: { message: "Đã xóa Ticket" } }); }
        catch (deleteError) { setError(getTicketErrorMessage(deleteError)); setConfirmDelete(false); }
        finally { setDeleting(false); }
    };

    if (loading) return <div className="flex min-h-72 items-center justify-center"><CircularProgress /></div>;
    if (!ticket) return <Alert severity="error" action={<button type="button" className="font-medium" onClick={() => navigate("/tickets")}>Về danh sách</button>}>{error || "Không tìm thấy Ticket."}</Alert>;

    return (
        <div className="max-w-5xl">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
                <button type="button" onClick={() => navigate("/tickets")} className="flex items-center gap-2 text-sm text-(--crm-text-secondary) hover:text-(--crm-heading)"><ArrowLeft size={17} /> Quay lại</button>
                <div className="flex flex-wrap gap-2">
                    {ticket.customerId > 0 && (
                        <button
                            type="button"
                            onClick={() =>
                                navigate(
                                    `/reminders/new?entityType=CUSTOMER&entityId=${ticket.customerId}&days=7&returnTo=${encodeURIComponent(
                                        `/tickets/${ticketId}`,
                                    )}&title=${encodeURIComponent(
                                        `Chăm sóc sau bán 7 ngày — ${ticket.customerName || `Khách hàng #${ticket.customerId}`}`,
                                    )}`,
                                )
                            }
                            className="crm-btn crm-btn--secondary"
                        >
                            <CalendarDays size={16} /> Đặt lịch chăm sóc sau 7 ngày
                        </button>
                    )}
                    <button type="button" onClick={() => navigate("/chat")} className="crm-btn crm-btn--secondary">
                        <MessageSquare size={16} /> Chat nội bộ
                    </button>
                    <button type="button" onClick={() => navigate(`/tickets/${ticketId}/edit`)} className="crm-btn crm-btn--secondary"><Pencil size={16} /> Chỉnh sửa</button>
                    <button type="button" onClick={() => setConfirmDelete(true)} className="crm-btn crm-btn--secondary crm-danger-action"><Trash2 size={16} /> Xóa</button>
                </div>
            </div>
            {error && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>{error}</Alert>}
            <section className="mb-5 crm-card crm-card__body"><div className="flex flex-wrap items-start justify-between gap-4"><div><p className="text-sm font-medium text-(--crm-text-secondary)">Ticket #{ticket.id}</p><h1 className="crm-page-title">{ticket.subject}</h1></div><div className="flex gap-2"><TicketPriorityBadge priority={ticket.priority} /><TicketStatusBadge status={ticket.status} /></div></div></section>
            <section className="mb-5 crm-card crm-card__body">
                <h2 className="font-semibold text-(--crm-heading)">Thao tác nhanh</h2>
                <div className={`mt-4 grid grid-cols-1 gap-4 border-t border-(--crm-border-subtle) pt-4 ${canAssign ? "md:grid-cols-2" : ""}`}>
                    <TextField
                        select
                        label="Đổi trạng thái"
                        value={ticket.status}
                        disabled={updating !== null}
                        onChange={(event) => void handleStatusChange(event.target.value as TicketStatus)}
                        helperText={updating === "status" ? "Đang cập nhật..." : "Chọn trạng thái mới"}
                    >
                        {TICKET_STATUS_OPTIONS.map((option) => (
                            <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>
                        ))}
                    </TextField>
                    {canAssign && (
                        <TextField
                            select
                            label="Phân công nhân viên hỗ trợ"
                            value={ticket.supportId ?? ""}
                            disabled={updating !== null}
                            onChange={(event) => void handleAssign(String(event.target.value))}
                            helperText={updating === "assign" ? "Đang phân công..." : "Chọn nhân viên Support phụ trách"}
                        >
                            <MenuItem value="">Chưa phân công</MenuItem>
                            {supportAgents.map((agent) => (
                                <MenuItem key={agent.id} value={agent.id}>
                                    {agent.name} ({agent.email})
                                </MenuItem>
                            ))}
                        </TextField>
                    )}
                </div>
            </section>

            {(ticket.status === "CLOSED" || ticket.status === "RESOLVED") && (
                <section className="mb-5 crm-card crm-card__body border-emerald-300 dark:border-emerald-800 bg-emerald-50/50 dark:bg-emerald-950/20">
                    <div className="flex flex-wrap items-center justify-between gap-4">
                        <div className="flex items-center gap-3">
                            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-emerald-600 text-white shadow-xs">
                                <HeartHandshake size={20} />
                            </span>
                            <div>
                                <h3 className="text-sm font-bold text-emerald-950 dark:text-emerald-100">
                                    Đánh giá mức độ hài lòng của khách hàng (CSAT)
                                </h3>
                                <p className="text-xs text-emerald-700 dark:text-emerald-400">
                                    Khảo sát chất lượng dịch vụ sau khi xử lý hoàn thành Ticket
                                </p>
                            </div>
                        </div>
                        <div className="flex items-center gap-1.5">
                            {[1, 2, 3, 4, 5].map((star) => (
                                <button
                                    key={star}
                                    type="button"
                                    onClick={() => {
                                        setSatisfaction(star);
                                        localStorage.setItem(`crm-soa.ticket-csat.${ticketId}`, String(star));
                                        setMessage(`Đã ghi nhận đánh giá CSAT: ${star}/5 sao`);
                                    }}
                                    className="p-1 text-amber-500 hover:scale-125 transition cursor-pointer"
                                    title={`${star} sao`}
                                >
                                    <Star
                                        size={22}
                                        className={satisfaction && satisfaction >= star ? "fill-amber-400 text-amber-500" : "text-gray-300 dark:text-gray-600"}
                                    />
                                </button>
                            ))}
                            <span className="ml-2 text-xs font-semibold text-(--crm-heading)">
                                {satisfaction ? `${satisfaction}/5 sao` : "Chưa đánh giá"}
                            </span>
                        </div>
                    </div>
                </section>
            )}
            <section className="crm-detail-card"><div className="crm-detail-card__header"><h2 className="font-semibold text-(--crm-heading)">Thông tin Ticket</h2></div><div className="crm-property-grid crm-detail-card__body"><div className="flex gap-3 min-w-0"><Users size={18} className="text-(--crm-text-muted)" /><div><p className="crm-property__label">Khách hàng</p><button type="button" onClick={() => navigate(`/customers/${ticket.customerId}`)} className="mt-1 text-sm font-medium text-(--crm-primary) hover:underline">{ticket.customerName || `Khách hàng #${ticket.customerId}`}</button></div></div><div className="flex gap-3 min-w-0"><UserRound size={18} className="text-(--crm-text-muted)" /><div><p className="crm-property__label">Phân công cho</p><p className="crm-property__value">{ticket.assignedTo || "—"}</p></div></div><div className="flex gap-3 min-w-0"><CalendarDays size={18} className="text-(--crm-text-muted)" /><div><p className="crm-property__label">Ngày tạo</p><p className="crm-property__value">{dateTimeFormatter.format(new Date(ticket.createdAt))}</p></div></div><div className="flex gap-3 min-w-0"><Clock3 size={18} className="text-(--crm-text-muted)" /><div><p className="crm-property__label">Thời hạn SLA</p><p className="crm-property__value">{ticket.slaDeadline ? dateTimeFormatter.format(new Date(ticket.slaDeadline)) : "—"}</p></div></div><div className="flex gap-3 min-w-0"><CalendarDays size={18} className="text-(--crm-text-muted)" /><div><p className="crm-property__label">Cập nhật lần cuối</p><p className="crm-property__value">{ticket.updatedAt ? dateTimeFormatter.format(new Date(ticket.updatedAt)) : "—"}</p></div></div><div className="crm-field--full"><div className="flex gap-3"><FileText size={18} className="text-(--crm-text-muted)" /><div><p className="crm-property__label">Mô tả</p><p className="mt-1 whitespace-pre-wrap text-sm text-(--crm-heading)">{ticket.description}</p></div></div></div></div></section>
            <ConfirmDialog open={confirmDelete} title="Xóa Ticket?" description={`Ticket #${ticket.id} sẽ bị xóa vĩnh viễn. Bạn có chắc chắn?`} loading={deleting} onClose={() => setConfirmDelete(false)} onConfirm={handleDelete} />
            <Snackbar open={Boolean(message)} autoHideDuration={3000} onClose={() => setMessage("")} message={message} />
        </div>
    );
}
