import { Alert, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle } from "@mui/material";
import { Check, Shuffle, UserCheck, Users, X } from "lucide-react";
import { useMemo, useState } from "react";

import {
    getTicketErrorMessage,
    ticketService,
    type SupportAgentOption,
} from "../../services/ticketService";
import type { Ticket } from "../../types/ticket";
import TicketPriorityBadge from "./TicketPriorityBadge";

interface TicketAssignmentModalProps {
    open: boolean;
    onClose: () => void;
    onSuccess: (message: string) => void;
    supportAgents: SupportAgentOption[];
    allTickets: Ticket[];
}

type AssignMode = "AUTO" | "MANUAL";
type TicketScope = "UNASSIGNED" | "ALL_ACTIVE";

export default function TicketAssignmentModal({
    open,
    onClose,
    onSuccess,
    supportAgents,
    allTickets,
}: TicketAssignmentModalProps) {
    const activeLoadByAgent = useMemo(() => {
        const counts = new Map<number, number>();
        for (const agent of supportAgents) {
            counts.set(agent.id, 0);
        }
        for (const t of allTickets) {
            if (t.supportId && t.status !== "CLOSED" && t.status !== "RESOLVED") {
                counts.set(t.supportId, (counts.get(t.supportId) ?? 0) + 1);
            }
        }
        return counts;
    }, [allTickets, supportAgents]);

    const unassignedOpenTickets = useMemo(
        () =>
            allTickets.filter(
                (t) => !t.supportId && t.status !== "CLOSED" && t.status !== "RESOLVED",
            ),
        [allTickets],
    );

    const activeTickets = useMemo(
        () =>
            allTickets.filter(
                (t) => t.status !== "CLOSED" && t.status !== "RESOLVED",
            ),
        [allTickets],
    );

    const [mode, setMode] = useState<AssignMode>("AUTO");
    const [selectedAutoAgentIds, setSelectedAutoAgentIds] = useState<number[]>(() =>
        supportAgents.map((a) => a.id),
    );
    const [ticketScope, setTicketScope] = useState<TicketScope>(() =>
        unassignedOpenTickets.length > 0 ? "UNASSIGNED" : "ALL_ACTIVE",
    );
    const [selectedTicketIds, setSelectedTicketIds] = useState<number[]>(() =>
        unassignedOpenTickets.map((t) => t.id),
    );
    const [manualTargetAgentId, setManualTargetAgentId] = useState<number | "">(() => {
        if (supportAgents.length === 0) return "";
        const leastLoaded = [...supportAgents].sort(
            (a, b) => (activeLoadByAgent.get(a.id) ?? 0) - (activeLoadByAgent.get(b.id) ?? 0),
        )[0];
        return leastLoaded?.id ?? "";
    });
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");

    const manualTicketList = ticketScope === "UNASSIGNED" ? unassignedOpenTickets : activeTickets;

    const toggleAutoAgent = (agentId: number) => {
        setSelectedAutoAgentIds((prev) =>
            prev.includes(agentId)
                ? prev.length > 1
                    ? prev.filter((id) => id !== agentId)
                    : prev
                : [...prev, agentId],
        );
    };

    const toggleTicket = (ticketId: number) => {
        setSelectedTicketIds((prev) =>
            prev.includes(ticketId) ? prev.filter((id) => id !== ticketId) : [...prev, ticketId],
        );
    };

    const handleToggleAllManualTickets = () => {
        const visibleIds = manualTicketList.map((t) => t.id);
        const allSelected = visibleIds.length > 0 && visibleIds.every((id) => selectedTicketIds.includes(id));
        setSelectedTicketIds(allSelected ? [] : visibleIds);
    };

    const handleRunAutoAssign = async () => {
        const chosenAgents = supportAgents.filter((a) => selectedAutoAgentIds.includes(a.id));
        if (chosenAgents.length === 0) {
            setError("Vui lòng chọn ít nhất 1 nhân viên Hỗ trợ để tham gia phân bổ.");
            return;
        }
        setSubmitting(true);
        setError("");
        try {
            const res = await ticketService.autoAssignTickets(
                chosenAgents.map((a) => ({ id: a.id, name: a.name })),
            );
            if (res.assignedCount === 0) {
                onSuccess("Hiện không có Ticket chưa phân công nào cần chia.");
            } else {
                onSuccess(
                    `Đã phân bổ tự động ${res.assignedCount} Ticket cân bằng tải cho ${chosenAgents.length} nhân viên Hỗ trợ.`,
                );
            }
            onClose();
        } catch (err) {
            setError(getTicketErrorMessage(err));
        } finally {
            setSubmitting(false);
        }
    };

    const handleRunManualAssign = async () => {
        if (selectedTicketIds.length === 0) {
            setError("Vui lòng chọn ít nhất 1 Ticket để phân công.");
            return;
        }
        if (!manualTargetAgentId) {
            setError("Vui lòng chọn nhân viên Hỗ trợ nhận nhiệm vụ.");
            return;
        }
        const targetAgent = supportAgents.find((a) => a.id === manualTargetAgentId);
        if (!targetAgent) {
            setError("Nhân viên Hỗ trợ được chọn không hợp lệ.");
            return;
        }

        setSubmitting(true);
        setError("");
        try {
            await Promise.all(
                selectedTicketIds.map((ticketId) =>
                    ticketService.assignTicket(ticketId, targetAgent.id, targetAgent.name),
                ),
            );
            onSuccess(
                `Đã phân công ${selectedTicketIds.length} Ticket cho ${targetAgent.name}.`,
            );
            onClose();
        } catch (err) {
            setError(getTicketErrorMessage(err));
        } finally {
            setSubmitting(false);
        }
    };

    const selectedTargetAgent = supportAgents.find((a) => a.id === manualTargetAgentId);

    return (
        <Dialog
            open={open}
            onClose={submitting ? undefined : onClose}
            maxWidth="md"
            fullWidth
            slotProps={{
                paper: {
                    sx: {
                        borderRadius: "14px",
                        backgroundColor: "var(--crm-surface)",
                        color: "var(--crm-text)",
                        border: "1px solid var(--crm-border)",
                    },
                },
            }}
        >
            <DialogTitle sx={{ pb: 1.5, borderBottom: "1px solid var(--crm-border-subtle)" }}>
                <div className="flex items-center justify-between gap-3">
                    <div>
                        <h2 className="text-lg font-bold text-(--crm-heading)">
                            Phân bổ & Giao nhiệm vụ Ticket (Support)
                        </h2>
                        <p className="mt-0.5 text-xs font-normal text-(--crm-text-secondary)">
                            Chọn phân bổ tự động cân bằng tải hoặc chỉ định trực tiếp nhân viên hỗ trợ xử lý
                        </p>
                    </div>
                    <button
                        type="button"
                        onClick={onClose}
                        disabled={submitting}
                        className="rounded-lg p-1.5 text-(--crm-text-muted) hover:bg-(--crm-surface-hover) hover:text-(--crm-heading)"
                        aria-label="Đóng"
                    >
                        <X size={18} />
                    </button>
                </div>

                {/* Mode Switch Tabs */}
                <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl bg-(--crm-surface-subtle) p-1">
                    <button
                        type="button"
                        onClick={() => {
                            setMode("AUTO");
                            setError("");
                        }}
                        className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                            mode === "AUTO"
                                ? "bg-(--crm-surface) text-(--crm-primary) shadow-xs"
                                : "text-(--crm-text-secondary) hover:text-(--crm-heading)"
                        }`}
                    >
                        <Shuffle size={15} />
                        Phân bổ tự động
                        {unassignedOpenTickets.length > 0 && (
                            <span className="rounded-full bg-amber-500 px-1.5 py-0.5 text-[10px] font-bold text-white">
                                {unassignedOpenTickets.length}
                            </span>
                        )}
                    </button>
                    <button
                        type="button"
                        onClick={() => {
                            setMode("MANUAL");
                            setError("");
                        }}
                        className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                            mode === "MANUAL"
                                ? "bg-(--crm-surface) text-(--crm-primary) shadow-xs"
                                : "text-(--crm-text-secondary) hover:text-(--crm-heading)"
                        }`}
                    >
                        <UserCheck size={15} />
                        Tự chọn người phụ trách
                    </button>
                </div>
            </DialogTitle>

            <DialogContent sx={{ pt: 2.5, pb: 2 }}>
                {error && (
                    <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
                        {error}
                    </Alert>
                )}

                {mode === "AUTO" ? (
                    <div className="space-y-4">
                        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-(--crm-border-subtle) bg-(--crm-surface-subtle) p-3.5">
                            <div>
                                <p className="text-sm font-semibold text-(--crm-heading)">
                                    Chế độ cân bằng tải tự động (Least-Loaded)
                                </p>
                                <p className="mt-0.5 text-xs text-(--crm-text-secondary)">
                                    Hệ thống ưu tiên chia các Ticket đang mở chưa có người nhận cho nhân viên đang có ít Ticket mở nhất trong nhóm được chọn.
                                </p>
                            </div>
                            <div className="rounded-lg bg-(--crm-surface) px-3 py-1.5 text-center border border-(--crm-border)">
                                <p className="text-[11px] text-(--crm-text-secondary)">Chưa phân công</p>
                                <p className="text-lg font-bold text-amber-600 dark:text-amber-400">
                                    {unassignedOpenTickets.length}
                                </p>
                            </div>
                        </div>

                        <div>
                            <div className="mb-2 flex items-center justify-between">
                                <span className="flex items-center gap-1.5 text-xs font-semibold text-(--crm-heading)">
                                    <Users size={14} />
                                    Nhân viên Support tham gia nhận việc ({selectedAutoAgentIds.length}/{supportAgents.length})
                                </span>
                                <button
                                    type="button"
                                    onClick={() =>
                                        setSelectedAutoAgentIds(
                                            selectedAutoAgentIds.length === supportAgents.length
                                                ? supportAgents.slice(0, 1).map((a) => a.id)
                                                : supportAgents.map((a) => a.id),
                                        )
                                    }
                                    className="text-xs font-medium text-(--crm-primary) hover:underline"
                                >
                                    {selectedAutoAgentIds.length === supportAgents.length ? "Giữ lại 1 người" : "Chọn tất cả"}
                                </button>
                            </div>

                            <div className="grid max-h-64 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
                                {supportAgents.map((agent) => {
                                    const checked = selectedAutoAgentIds.includes(agent.id);
                                    const load = activeLoadByAgent.get(agent.id) ?? 0;
                                    return (
                                        <button
                                            key={agent.id}
                                            type="button"
                                            onClick={() => toggleAutoAgent(agent.id)}
                                            className={`flex items-center justify-between gap-2 rounded-xl border p-2.5 text-left transition ${
                                                checked
                                                    ? "border-(--crm-primary) bg-(--crm-info-soft)/40"
                                                    : "border-(--crm-border-subtle) bg-(--crm-surface) opacity-70 hover:opacity-100"
                                            }`}
                                        >
                                            <div className="flex min-w-0 items-center gap-2.5">
                                                <span
                                                    className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border text-white ${
                                                        checked
                                                            ? "border-(--crm-primary) bg-(--crm-primary)"
                                                            : "border-(--crm-border) bg-transparent"
                                                    }`}
                                                >
                                                    {checked && <Check size={13} />}
                                                </span>
                                                <div className="min-w-0">
                                                    <p className="truncate text-sm font-semibold text-(--crm-heading)">
                                                        {agent.name}
                                                    </p>
                                                    <p className="truncate text-[11px] text-(--crm-text-secondary)">
                                                        {agent.department || agent.email}
                                                    </p>
                                                </div>
                                            </div>
                                            <span className="shrink-0 rounded-full bg-(--crm-surface-subtle) px-2 py-0.5 text-[11px] font-medium text-(--crm-text-secondary)">
                                                {load} đang mở
                                            </span>
                                        </button>
                                    );
                                })}
                            </div>
                        </div>
                    </div>
                ) : (
                    <div className="space-y-4">
                        {/* Step 1: Pick Tickets */}
                        <div>
                            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                                <div className="flex items-center gap-2">
                                    <span className="text-xs font-semibold text-(--crm-heading)">
                                        1. Chọn Ticket cần giao ({selectedTicketIds.length} đã chọn)
                                    </span>
                                    <div className="flex rounded-lg border border-(--crm-border) p-0.5 text-[11px]">
                                        <button
                                            type="button"
                                            onClick={() => {
                                                setTicketScope("UNASSIGNED");
                                                setSelectedTicketIds(unassignedOpenTickets.map((t) => t.id));
                                            }}
                                            className={`rounded-md px-2 py-0.5 font-medium transition ${
                                                ticketScope === "UNASSIGNED"
                                                    ? "bg-(--crm-primary) text-white"
                                                    : "text-(--crm-text-secondary)"
                                            }`}
                                        >
                                            Chưa phân công ({unassignedOpenTickets.length})
                                        </button>
                                        <button
                                            type="button"
                                            onClick={() => {
                                                setTicketScope("ALL_ACTIVE");
                                                setSelectedTicketIds([]);
                                            }}
                                            className={`rounded-md px-2 py-0.5 font-medium transition ${
                                                ticketScope === "ALL_ACTIVE"
                                                    ? "bg-(--crm-primary) text-white"
                                                    : "text-(--crm-text-secondary)"
                                            }`}
                                        >
                                            Tất cả đang mở ({activeTickets.length})
                                        </button>
                                    </div>
                                </div>
                                {manualTicketList.length > 0 && (
                                    <button
                                        type="button"
                                        onClick={handleToggleAllManualTickets}
                                        className="text-xs font-medium text-(--crm-primary) hover:underline"
                                    >
                                        {manualTicketList.every((t) => selectedTicketIds.includes(t.id))
                                            ? "Bỏ chọn tất cả"
                                            : "Chọn tất cả"}
                                    </button>
                                )}
                            </div>

                            {manualTicketList.length === 0 ? (
                                <div className="rounded-xl border border-dashed border-(--crm-border) py-6 text-center text-xs text-(--crm-text-secondary)">
                                    Không có Ticket nào trong nhóm này. Chuyển sang tab &ldquo;Tất cả đang mở&rdquo; nếu muốn điều chuyển lại Ticket.
                                </div>
                            ) : (
                                <div className="max-h-48 divide-y divide-(--crm-border-subtle) overflow-y-auto rounded-xl border border-(--crm-border-subtle)">
                                    {manualTicketList.map((ticket) => {
                                        const checked = selectedTicketIds.includes(ticket.id);
                                        return (
                                            <label
                                                key={ticket.id}
                                                className={`flex cursor-pointer items-center justify-between gap-3 px-3 py-2.5 transition ${
                                                    checked ? "bg-(--crm-info-soft)/35" : "hover:bg-(--crm-surface-hover)"
                                                }`}
                                            >
                                                <div className="flex min-w-0 items-center gap-2.5">
                                                    <input
                                                        type="checkbox"
                                                        checked={checked}
                                                        onChange={() => toggleTicket(ticket.id)}
                                                        className="h-4 w-4 rounded accent-(--crm-primary)"
                                                    />
                                                    <div className="min-w-0">
                                                        <p className="truncate text-sm font-medium text-(--crm-heading)">
                                                            <span className="mr-1 font-mono text-xs text-(--crm-text-secondary)">
                                                                #{ticket.id}
                                                            </span>
                                                            {ticket.subject}
                                                        </p>
                                                        <p className="truncate text-[11px] text-(--crm-text-secondary)">
                                                            {ticket.customerName || `Khách hàng #${ticket.customerId}`}
                                                            {" · "}
                                                            {ticket.assignedTo ? `Hiện tại: ${ticket.assignedTo}` : "Chưa phân công"}
                                                        </p>
                                                    </div>
                                                </div>
                                                <div className="shrink-0">
                                                    <TicketPriorityBadge priority={ticket.priority} />
                                                </div>
                                            </label>
                                        );
                                    })}
                                </div>
                            )}
                        </div>

                        {/* Step 2: Pick Target Support Agent */}
                        <div>
                            <p className="mb-2 text-xs font-semibold text-(--crm-heading)">
                                2. Chọn nhân viên Hỗ trợ tiếp nhận
                            </p>
                            <div className="grid max-h-44 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
                                {supportAgents.map((agent) => {
                                    const selected = manualTargetAgentId === agent.id;
                                    const load = activeLoadByAgent.get(agent.id) ?? 0;
                                    return (
                                        <button
                                            key={agent.id}
                                            type="button"
                                            onClick={() => setManualTargetAgentId(agent.id)}
                                            className={`flex items-center justify-between gap-2 rounded-xl border p-2.5 text-left transition ${
                                                selected
                                                    ? "border-(--crm-primary) bg-(--crm-info-soft)/50 ring-1 ring-(--crm-primary)"
                                                    : "border-(--crm-border-subtle) bg-(--crm-surface) hover:bg-(--crm-surface-hover)"
                                            }`}
                                        >
                                            <div className="min-w-0">
                                                <p className="truncate text-sm font-semibold text-(--crm-heading)">
                                                    {agent.name}
                                                </p>
                                                <p className="truncate text-[11px] text-(--crm-text-secondary)">
                                                    {agent.department || agent.email}
                                                </p>
                                            </div>
                                            <span className="shrink-0 rounded-full bg-(--crm-surface-subtle) px-2 py-0.5 text-[11px] font-medium text-(--crm-text-secondary)">
                                                {load} đang mở
                                            </span>
                                        </button>
                                    );
                                })}
                            </div>
                        </div>
                    </div>
                )}
            </DialogContent>

            <DialogActions sx={{ px: 3, py: 2, borderTop: "1px solid var(--crm-border-subtle)" }}>
                <button
                    type="button"
                    onClick={onClose}
                    disabled={submitting}
                    className="crm-btn crm-btn--secondary"
                >
                    Đóng
                </button>
                {mode === "AUTO" ? (
                    <button
                        type="button"
                        disabled={submitting || unassignedOpenTickets.length === 0 || selectedAutoAgentIds.length === 0}
                        onClick={() => void handleRunAutoAssign()}
                        className="crm-btn crm-btn--primary"
                    >
                        {submitting ? <CircularProgress size={15} color="inherit" /> : <Shuffle size={15} />}
                        {submitting
                            ? "Đang phân bổ..."
                            : `Phân bổ tự động (${unassignedOpenTickets.length} Ticket)`}
                    </button>
                ) : (
                    <button
                        type="button"
                        disabled={submitting || selectedTicketIds.length === 0 || !manualTargetAgentId}
                        onClick={() => void handleRunManualAssign()}
                        className="crm-btn crm-btn--primary"
                    >
                        {submitting ? <CircularProgress size={15} color="inherit" /> : <UserCheck size={15} />}
                        {submitting
                            ? "Đang giao việc..."
                            : `Giao ${selectedTicketIds.length} Ticket${selectedTargetAgent ? ` cho ${selectedTargetAgent.name}` : ""}`}
                    </button>
                )}
            </DialogActions>
        </Dialog>
    );
}
