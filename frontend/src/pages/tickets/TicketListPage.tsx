import { Alert, CircularProgress, Snackbar } from "@mui/material";
import {
    AlertTriangle,
    CheckCircle2,
    Clock3,
    Flame,
    Inbox,
    Plus,
    RefreshCw,
    Search,
    Shuffle,
    TicketIcon,
    Wrench,
} from "lucide-react";
import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import TicketAssignmentModal from "../../components/tickets/TicketAssignmentModal";
import TicketPriorityBadge from "../../components/tickets/TicketPriorityBadge";
import TicketStatusBadge from "../../components/tickets/TicketStatusBadge";
import {
    getTicketErrorMessage,
    ticketService,
    type SupportAgentOption,
    type TicketListResponse,
} from "../../services/ticketService";
import { useAuthStore } from "../../stores/authStore";
import type { Ticket, TicketPriority, TicketStatus } from "../../types/ticket";
import { getTicketSla } from "../../utils/ticketSla";
import {
    TICKET_PRIORITY_OPTIONS,
    TICKET_STATUS_OPTIONS,
} from "../../utils/ticketOptions";

const EMPTY_RESULT: TicketListResponse = {
    content: [],
    page: 0,
    size: 10,
    totalElements: 0,
    totalPages: 0,
};

const dateFormatter = new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
});

const SLA_COLOR: Record<string, string> = {
    ON_TRACK: "bg-(--crm-success-soft) text-(--crm-green-dark)",
    AT_RISK: "bg-(--crm-info-soft) text-(--crm-primary)",
    OVERDUE: "bg-(--crm-danger-soft) text-(--crm-danger)",
    COMPLETED: "bg-(--crm-surface-hover) text-(--crm-text-secondary)",
};

export default function TicketListPage() {
    const navigate = useNavigate();
    const location = useLocation();
    const user = useAuthStore((state) => state.user);
    const canAssign = user?.role === "ADMIN" || user?.role === "MANAGER";

    const routeMessage =
        typeof location.state === "object" &&
        location.state &&
        "message" in location.state &&
        typeof location.state.message === "string"
            ? location.state.message
            : "";

    const [message, setMessage] = useState(routeMessage);
    const [result, setResult] = useState(EMPTY_RESULT);
    const [allTickets, setAllTickets] = useState<Ticket[]>([]);
    const [supportAgents, setSupportAgents] = useState<SupportAgentOption[]>([]);
    const [page, setPage] = useState(0);
    const [pageSize, setPageSize] = useState(10);
    const [search, setSearch] = useState("");
    const deferredSearch = useDeferredValue(search);
    const [status, setStatus] = useState<TicketStatus | "">("");
    const [priority, setPriority] = useState<TicketPriority | "">("");
    const [assigneeFilter, setAssigneeFilter] = useState<number | "UNASSIGNED" | "">("");
    const [assignmentModalOpen, setAssignmentModalOpen] = useState(false);
    const [assigningTicketId, setAssigningTicketId] = useState<number | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [refreshKey, setRefreshKey] = useState(0);

    useEffect(() => {
        if (!canAssign) return;
        let active = true;
        ticketService.getSupportAgents()
            .then((agents) => { if (active) setSupportAgents(agents); })
            .catch(() => { /* ignore */ });
        return () => { active = false; };
    }, [canAssign]);

    useEffect(() => {
        let active = true;

        const loadTickets = async () => {
            setLoading(true);
            setError("");

            try {
                const [pageData, summaryData, unassignedData] = await Promise.all([
                    ticketService.getTickets(
                        page,
                        pageSize,
                        deferredSearch,
                        status,
                        priority,
                        canAssign ? assigneeFilter : "",
                    ),
                    ticketService.getTickets(0, 100),
                    canAssign
                        ? ticketService.getTickets(0, 100, "", "", "", "UNASSIGNED")
                        : Promise.resolve(EMPTY_RESULT),
                ]);

                if (active) {
                    setResult(pageData);
                    const mergedById = new Map<number, Ticket>();
                    for (const t of summaryData.content) mergedById.set(t.id, t);
                    for (const t of unassignedData.content) mergedById.set(t.id, t);
                    setAllTickets(Array.from(mergedById.values()));
                }
            } catch (loadError) {
                if (active) {
                    setError(getTicketErrorMessage(loadError));
                }
            } finally {
                if (active) {
                    setLoading(false);
                }
            }
        };

        void loadTickets();

        return () => {
            active = false;
        };
    }, [assigneeFilter, canAssign, deferredSearch, page, pageSize, priority, refreshKey, status]);

    const unassignedOpenCount = useMemo(
        () =>
            allTickets.filter(
                (t) => !t.supportId && t.status !== "CLOSED" && t.status !== "RESOLVED",
            ).length,
        [allTickets],
    );

    const handleInlineAssign = async (ticketId: number, selectedValue: string) => {
        setAssigningTicketId(ticketId);
        setError("");
        try {
            const supportId = selectedValue ? Number(selectedValue) : null;
            const agent = supportId ? supportAgents.find((a) => a.id === supportId) : undefined;
            const updated = await ticketService.assignTicket(ticketId, supportId, agent?.name ?? "");
            setResult((prev) => ({
                ...prev,
                content: prev.content.map((t) => (t.id === ticketId ? updated : t)),
            }));
            setAllTickets((prev) => prev.map((t) => (t.id === ticketId ? updated : t)));
            setMessage(
                supportId
                    ? `Đã phân công Ticket #${ticketId} cho ${agent?.name ?? `Support #${supportId}`}`
                    : `Đã gỡ phân công Ticket #${ticketId}`,
            );
        } catch (err) {
            setError(getTicketErrorMessage(err));
        } finally {
            setAssigningTicketId(null);
        }
    };

    const pageNumbers = useMemo(() => {
        const start = Math.max(
            0,
            Math.min(page - 2, result.totalPages - 5),
        );

        return Array.from(
            { length: Math.min(5, result.totalPages) },
            (_, index) => start + index,
        );
    }, [page, result.totalPages]);

    const overdueCount = allTickets.filter(
        (ticket) =>
            getTicketSla(
                ticket.createdAt,
                ticket.priority,
                ticket.status,
                ticket.slaDeadline,
            ).state === "OVERDUE",
    ).length;

    const atRiskCount = allTickets.filter(
        (ticket) =>
            getTicketSla(
                ticket.createdAt,
                ticket.priority,
                ticket.status,
                ticket.slaDeadline,
            ).state === "AT_RISK",
    ).length;

    const summaries = [
        {
            label: "Đang mở",
            value: allTickets.filter(
                (ticket) => ticket.status === "OPEN",
            ).length,
            icon: Inbox,
            tone: "blue",
        },
        {
            label: "Đang xử lý",
            value: allTickets.filter(
                (ticket) => ticket.status === "IN_PROGRESS",
            ).length,
            icon: Wrench,
            tone: "purple",
        },
        {
            label: "Đã giải quyết",
            value: allTickets.filter(
                (ticket) => ticket.status === "RESOLVED",
            ).length,
            icon: CheckCircle2,
            tone: "green",
        },
        {
            label: "Khẩn cấp",
            value: allTickets.filter(
                (ticket) => ticket.priority === "URGENT",
            ).length,
            icon: Flame,
            tone: "rose",
        },
        {
            label: "SLA quá hạn",
            value: overdueCount,
            icon: AlertTriangle,
            tone: "rose",
        },
        {
            label: "SLA sắp đến hạn",
            value: atRiskCount,
            icon: Clock3,
            tone: "amber",
        },
    ] as const;

    const from =
        result.totalElements === 0 ? 0 : page * pageSize + 1;

    const to = Math.min(
        (page + 1) * pageSize,
        result.totalElements,
    );

    return (
        <div>
            <div className="crm-page-header">
                <div>
                    <h1 className="crm-page-title">Tickets</h1>
                    <p className="crm-page-description">
                        {canAssign
                            ? "Quản lý và phân bổ yêu cầu hỗ trợ khách hàng cho đội ngũ CSKH"
                            : "Quản lý các yêu cầu hỗ trợ khách hàng được phân công cho bạn"}
                    </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                    {canAssign && (
                        <button
                            type="button"
                            disabled={supportAgents.length === 0}
                            onClick={() => setAssignmentModalOpen(true)}
                            className="crm-btn crm-btn--secondary"
                            title="Mở bảng phân bổ tự động hoặc tự chọn nhân viên Support nhận Ticket"
                        >
                            <Shuffle size={15} />
                            Phân bổ Ticket
                            {unassignedOpenCount > 0 && (
                                <span className="ml-1 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-amber-500 px-1.5 text-[11px] font-bold text-white">
                                    {unassignedOpenCount}
                                </span>
                            )}
                        </button>
                    )}

                    <button
                        type="button"
                        onClick={() => navigate("/tickets/new")}
                        className="crm-btn crm-btn--primary"
                    >
                        <Plus size={16} />
                        Tạo Ticket
                    </button>
                </div>
            </div>

            <div className="crm-kpi-grid mb-5">
                {summaries.map(({ label, value, icon: Icon, tone }) => (
                    <div key={label} className={`crm-kpi crm-kpi--accent crm-tone--${tone}`}>
                        <div className="flex items-start justify-between">
                            <div>
                                <p className="crm-kpi__label">{label}</p>
                                <p className="crm-kpi__value">{value}</p>
                            </div>

                            <div className="crm-kpi__icon">
                                <Icon size={18} />
                            </div>
                        </div>
                    </div>
                ))}
            </div>

            <div className="crm-board">
                <div className="crm-toolbar crm-toolbar--board">
                    <label className="crm-search">
                        <Search
                            size={16}
                            className="mr-2 text-(--crm-text-muted)"
                        />

                        <input
                            type="search"
                            aria-label="Tìm kiếm Ticket"
                            value={search}
                            onChange={(event) => {
                                setSearch(event.target.value);
                                setPage(0);
                            }}
                            placeholder="Tìm tiêu đề, khách hàng, agent..."
                            className="w-full text-sm outline-none"
                        />
                    </label>

                    <select
                        aria-label="Lọc theo trạng thái"
                        value={status}
                        onChange={(event) => {
                            setStatus(
                                event.target.value as TicketStatus | "",
                            );
                            setPage(0);
                        }}
                        className="crm-filter-chip"
                    >
                        <option value="">Tất cả trạng thái</option>
                        {TICKET_STATUS_OPTIONS.map((option) => (
                            <option
                                key={option.value}
                                value={option.value}
                            >
                                {option.label}
                            </option>
                        ))}
                    </select>

                    <select
                        aria-label="Lọc theo độ ưu tiên"
                        value={priority}
                        onChange={(event) => {
                            setPriority(
                                event.target.value as TicketPriority | "",
                            );
                            setPage(0);
                        }}
                        className="crm-filter-chip"
                    >
                        <option value="">Tất cả ưu tiên</option>
                        {TICKET_PRIORITY_OPTIONS.map((option) => (
                            <option
                                key={option.value}
                                value={option.value}
                            >
                                {option.label}
                            </option>
                        ))}
                    </select>

                    {canAssign && (
                        <select
                            aria-label="Lọc theo nhân viên hỗ trợ"
                            value={assigneeFilter}
                            onChange={(event) => {
                                const val = event.target.value;
                                setAssigneeFilter(
                                    val === "" ? "" : val === "UNASSIGNED" ? "UNASSIGNED" : Number(val),
                                );
                                setPage(0);
                            }}
                            className="crm-filter-chip"
                        >
                            <option value="">Tất cả phân công</option>
                            <option value="UNASSIGNED">
                                Chưa phân công{unassignedOpenCount > 0 ? ` (${unassignedOpenCount})` : ""}
                            </option>
                            {supportAgents.map((agent) => (
                                <option key={agent.id} value={agent.id}>
                                    {agent.name}
                                </option>
                            ))}
                        </select>
                    )}

                    <button
                        type="button"
                        onClick={() =>
                            setRefreshKey((value) => value + 1)
                        }
                        className="crm-icon-btn ml-auto"
                        title="Làm mới"
                    >
                        <RefreshCw
                            size={16}
                            className={loading ? "animate-spin" : ""}
                        />
                    </button>
                </div>

                {error ? (
                    <div className="p-5">
                        <Alert severity="error">{error}</Alert>
                    </div>
                ) : loading ? (
                    <div className="flex min-h-72 items-center justify-center">
                        <CircularProgress />
                    </div>
                ) : result.content.length === 0 ? (
                    <div className="flex min-h-72 flex-col items-center justify-center text-center">
                        <div className="mb-3 rounded-full bg-(--crm-surface-hover) p-4 text-(--crm-text-muted)">
                            <TicketIcon size={28} />
                        </div>

                        <p className="font-medium text-(--crm-text)">
                            Không tìm thấy Ticket
                        </p>

                        <p className="crm-page-description">
                            Thử thay đổi từ khóa hoặc bộ lọc.
                        </p>
                    </div>
                ) : (
                    <div className="crm-table-wrap">
                        <table className="crm-table">
                            <thead>
                                <tr className="border-b border-(--crm-border) bg-(--crm-surface-subtle)">
                                    <th style={{ width: "5%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">ID</th>
                                    <th style={{ width: "21%" }} className="px-4 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Tiêu đề</th>
                                    <th style={{ width: "14%" }} className="px-4 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Khách hàng</th>
                                    <th style={{ width: "10%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Ưu tiên</th>
                                    <th style={{ width: "10%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Trạng thái</th>
                                    <th style={{ width: "13%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">SLA</th>
                                    <th style={{ width: "17%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Phân công</th>
                                    <th style={{ width: "10%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Ngày tạo</th>
                                </tr>
                            </thead>

                            <tbody>
                                {result.content.map((ticket) => {
                                    const sla = getTicketSla(
                                        ticket.createdAt,
                                        ticket.priority,
                                        ticket.status,
                                        ticket.slaDeadline,
                                    );

                                    return (
                                        <tr
                                            key={ticket.id}
                                            className="border-b border-(--crm-border-subtle) last:border-0 hover:bg-(--crm-surface-subtle)"
                                        >
                                            <td className="whitespace-nowrap px-5 py-4 text-center text-sm font-medium text-(--crm-text-secondary)">
                                                #{ticket.id}
                                            </td>

                                            <td className="px-5 py-4 text-center">
                                                <button
                                                    type="button"
                                                    onClick={() =>
                                                        navigate(
                                                            `/tickets/${ticket.id}`,
                                                        )
                                                    }
                                                    className="inline-block max-w-full truncate text-center text-sm font-medium text-(--crm-primary) hover:underline"
                                                    title={ticket.subject}
                                                >
                                                    {ticket.subject}
                                                </button>
                                            </td>

                                            <td className="px-5 py-4 text-center">
                                                <button
                                                    type="button"
                                                    onClick={() =>
                                                        navigate(
                                                            `/customers/${ticket.customerId}`,
                                                        )
                                                    }
                                                    className="inline-block max-w-full truncate text-center text-sm text-(--crm-text) hover:text-(--crm-primary) hover:underline"
                                                    title={ticket.customerName || `Khách hàng #${ticket.customerId}`}
                                                >
                                                    {ticket.customerName || `Khách hàng #${ticket.customerId}`}
                                                </button>
                                            </td>

                                            <td className="whitespace-nowrap px-5 py-4 text-center">
                                                <TicketPriorityBadge
                                                    priority={ticket.priority}
                                                />
                                            </td>

                                            <td className="whitespace-nowrap px-5 py-4 text-center">
                                                <TicketStatusBadge
                                                    status={ticket.status}
                                                />
                                            </td>

                                            <td className="whitespace-nowrap px-5 py-4 text-center">
                                                <div className="flex flex-col items-center gap-0.5">
                                                    <span
                                                        className={`inline-flex whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ${SLA_COLOR[sla.state]}`}
                                                        title={
                                                            sla.deadline
                                                                ? `Thời hạn giải quyết: ${dateFormatter.format(
                                                                      new Date(
                                                                          sla.deadline,
                                                                      ),
                                                                  )}`
                                                                : undefined
                                                        }
                                                    >
                                                        {sla.label}
                                                    </span>
                                                    {sla.deadline && (
                                                        <span
                                                            className="text-[11px] text-(--crm-text-muted)"
                                                            title="Thời hạn giải quyết vé (SLA do hệ thống tính toán)"
                                                        >
                                                            {dateFormatter.format(
                                                                new Date(sla.deadline),
                                                            )}
                                                        </span>
                                                    )}
                                                </div>
                                            </td>

                                            <td className="px-3 py-4 text-center text-sm text-(--crm-text-secondary)">
                                                {canAssign ? (
                                                    <select
                                                        aria-label={`Phân công Ticket #${ticket.id}`}
                                                        value={ticket.supportId ?? ""}
                                                        disabled={assigningTicketId === ticket.id}
                                                        onChange={(event) =>
                                                            void handleInlineAssign(ticket.id, event.target.value)
                                                        }
                                                        className="w-full rounded-md border border-(--crm-border) bg-(--crm-surface) px-2.5 py-1.5 text-sm text-(--crm-text) focus:border-(--crm-primary) focus:outline-none"
                                                    >
                                                        <option value="">Chưa phân công</option>
                                                        {supportAgents.map((agent) => (
                                                            <option key={agent.id} value={agent.id}>
                                                                {agent.name}
                                                            </option>
                                                        ))}
                                                    </select>
                                                ) : (
                                                    <span className="block truncate text-center" title={ticket.assignedTo || undefined}>
                                                        {ticket.assignedTo || "—"}
                                                    </span>
                                                )}
                                            </td>

                                            <td className="whitespace-nowrap px-5 py-4 text-center text-sm text-(--crm-text-secondary)">
                                                {dateFormatter.format(
                                                    new Date(ticket.createdAt),
                                                )}
                                            </td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>
                )}

                {!error && !loading && (
                    <div className="crm-pagination">
                        <div className="flex items-center gap-3 text-xs text-(--crm-text-secondary)">
                            <span>
                                Hiển thị {from}–{to} trong{" "}
                                {result.totalElements} Ticket
                            </span>

                            <select
                                aria-label="Số Ticket mỗi trang"
                                value={pageSize}
                                onChange={(event) => {
                                    setPageSize(Number(event.target.value));
                                    setPage(0);
                                }}
                                className="rounded border border-(--crm-border) px-2 py-1"
                            >
                                {[10, 20, 50].map((size) => (
                                    <option key={size} value={size}>
                                        {size}/trang
                                    </option>
                                ))}
                            </select>
                        </div>

                        <div className="flex gap-1">
                            <button
                                type="button"
                                aria-label="Trang trước"
                                disabled={page === 0}
                                onClick={() =>
                                    setPage((value) => value - 1)
                                }
                                className="rounded border border-(--crm-border) px-3 py-1.5 text-xs disabled:text-(--crm-text-disabled)"
                            >
                                Trước
                            </button>

                            {pageNumbers.map((number) => (
                                <button
                                    type="button"
                                    key={number}
                                    aria-label={`Trang ${number + 1}`}
                                    onClick={() => setPage(number)}
                                    className={`rounded px-3 py-1.5 text-xs ${
                                        number === page
                                            ? "bg-(--crm-primary) text-(--crm-on-primary)"
                                            : "border border-(--crm-border)"
                                    }`}
                                >
                                    {number + 1}
                                </button>
                            ))}

                            <button
                                type="button"
                                aria-label="Trang sau"
                                disabled={page + 1 >= result.totalPages}
                                onClick={() =>
                                    setPage((value) => value + 1)
                                }
                                className="rounded border border-(--crm-border) px-3 py-1.5 text-xs disabled:text-(--crm-text-disabled)"
                            >
                                Sau
                            </button>
                        </div>
                    </div>
                )}
            </div>

            {canAssign && assignmentModalOpen && (
                <TicketAssignmentModal
                    open
                    onClose={() => setAssignmentModalOpen(false)}
                    onSuccess={(msg) => {
                        setMessage(msg);
                        setRefreshKey((v) => v + 1);
                    }}
                    supportAgents={supportAgents}
                    allTickets={allTickets}
                />
            )}

            <Snackbar
                open={Boolean(message)}
                autoHideDuration={3000}
                onClose={() => setMessage("")}
                message={message}
            />
        </div>
    );
}
