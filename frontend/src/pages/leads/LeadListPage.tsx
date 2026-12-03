import PageHeader from "../../components/common/PageHeader";
import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { Alert, CircularProgress, Snackbar } from "@mui/material";
import { FileSpreadsheet, Plus, Radio, RefreshCw, Search, SlidersHorizontal } from "lucide-react";
import { useNavigate, useSearchParams } from "react-router-dom";

import ConfirmDialog from "../../components/common/ConfirmDialog";
import ConvertLeadModal from "../../components/leads/ConvertLeadModal";
import LeadAssignmentModal from "../../components/leads/LeadAssignmentModal";
import LeadChannelsModal from "../../components/leads/LeadChannelsModal";
import LeadImportModal from "../../components/leads/LeadImportModal";
import LeadTable from "../../components/leads/LeadTable";
import { aiService } from "../../services/aiService";
import { getErrorMessage, leadService, type LeadListResponse } from "../../services/leadService";
import { useAuthStore } from "../../stores/authStore";
import type { LeadAiPriority, LeadAiRankingItem } from "../../types/ai";
import type { Lead, LeadSource, LeadStatus } from "../../types/lead";
import { LEAD_SOURCE_OPTIONS, LEAD_STATUS_OPTIONS } from "../../utils/constants";

const EMPTY_RESULT: LeadListResponse = {
    content: [],
    page: 0,
    size: 10,
    totalElements: 0,
    totalPages: 0,
};

export default function LeadListPage() {
    const navigate = useNavigate();
    const [searchParams, setSearchParams] = useSearchParams();
    const [result, setResult] = useState(EMPTY_RESULT);
    const [page, setPage] = useState(0);
    const [pageSize, setPageSize] = useState(10);
    const search = searchParams.get("search") ?? "";
    const deferredSearch = useDeferredValue(search);
    const [status, setStatus] = useState<LeadStatus | "">("");
    const [source, setSource] = useState<LeadSource | "">("");
    const [aiPriorityFilter, setAiPriorityFilter] = useState<LeadAiPriority | "">("");
    const [sortByAi, setSortByAi] = useState<"none" | "desc" | "asc">("none");
    const [aiScores, setAiScores] = useState<Record<number, LeadAiRankingItem>>({});
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [leadToConvert, setLeadToConvert] = useState<Lead | null>(null);
    const [refreshKey, setRefreshKey] = useState(0);
    const [leadToDelete, setLeadToDelete] = useState<Lead | null>(null);
    const [deleting, setDeleting] = useState(false);
    const [message, setMessage] = useState("");
    const [importOpen, setImportOpen] = useState(false);
    const [channelsOpen, setChannelsOpen] = useState(false);
    const [assignmentOpen, setAssignmentOpen] = useState(false);

    const user = useAuthStore((state) => state.user);
    const isSales = user?.role === "SALES";

    useEffect(() => {
        let active = true;

        const loadLeads = async () => {
            setLoading(true);
            setError("");
            try {
                const data = await leadService.getLeads({
                    page,
                    size: pageSize,
                    search: deferredSearch,
                    status,
                    source,
                    assignedUserId: isSales ? user?.id : undefined,
                });
                if (active) setResult(data);
            } catch (loadError) {
                if (active) setError(getErrorMessage(loadError));
            } finally {
                if (active) setLoading(false);
            }
        };

        void loadLeads();
        return () => { active = false; };
    }, [deferredSearch, page, pageSize, refreshKey, source, status, isSales, user?.id]);

    useEffect(() => {
        if (!user || (user.role !== "ADMIN" && user.role !== "MANAGER" && user.role !== "SALES")) return;
        let active = true;
        void aiService
            .getLeadRanking({ page: 0, size: 100 })
            .then((ranking) => {
                if (!active) return;
                const map: Record<number, LeadAiRankingItem> = {};
                ranking.content.forEach((item) => {
                    map[item.leadId] = item;
                });
                setAiScores(map);
            })
            .catch(() => {
                // Graceful degradation: Leads page keeps working if AI service is down
            });
        return () => { active = false; };
    }, [refreshKey, user]);

    const visibleLeads = useMemo(() => {
        let items = result.content;
        if (aiPriorityFilter) {
            items = items.filter((lead) => aiScores[lead.id]?.priority === aiPriorityFilter);
        }
        if (sortByAi !== "none") {
            items = [...items].sort((a, b) => {
                const sa = aiScores[a.id]?.score ?? -1;
                const sb = aiScores[b.id]?.score ?? -1;
                return sortByAi === "desc" ? sb - sa : sa - sb;
            });
        }
        return items;
    }, [result.content, aiPriorityFilter, sortByAi, aiScores]);

    const pageNumbers = useMemo(() => {
        if (result.totalPages <= 1) return result.totalPages === 1 ? [0] : [];
        const start = Math.max(0, Math.min(page - 2, result.totalPages - 5));
        return Array.from({ length: Math.min(5, result.totalPages) }, (_, index) => start + index);
    }, [page, result.totalPages]);

    const handleDelete = async () => {
        if (!leadToDelete) return;
        setDeleting(true);
        try {
            await leadService.deleteLead(leadToDelete.id);
            setLeadToDelete(null);
            setMessage("Đã xóa Lead thành công.");
            if (result.content.length === 1 && page > 0) setPage((value) => value - 1);
            else setRefreshKey((value) => value + 1);
        } catch (deleteError) {
            setError(getErrorMessage(deleteError));
        } finally {
            setDeleting(false);
        }
    };

    const from = result.totalElements === 0 ? 0 : page * pageSize + 1;
    const to = Math.min((page + 1) * pageSize, result.totalElements);

    return (
        <div>
            <PageHeader
                title="Lead"
                description="Quản lý khách hàng tiềm năng"
                actions={
                    <div className="flex flex-wrap items-center gap-2">
                        {!isSales && (
                            <>
                                <button
                                    type="button"
                                    onClick={() => setAssignmentOpen(true)}
                                    className="inline-flex items-center gap-1.5 rounded-lg border border-(--crm-border) bg-(--crm-surface) px-3 py-2 text-xs font-semibold text-(--crm-text) hover:bg-(--crm-surface-hover) shadow-xs"
                                >
                                    <SlidersHorizontal size={14} className="text-(--crm-primary)" /> Phân bổ tự động
                                </button>
                                <button
                                    type="button"
                                    onClick={() => setChannelsOpen(true)}
                                    className="inline-flex items-center gap-1.5 rounded-lg border border-(--crm-border) bg-(--crm-surface) px-3 py-2 text-xs font-semibold text-(--crm-text) hover:bg-(--crm-surface-hover) shadow-xs"
                                >
                                    <Radio size={14} className="text-(--crm-primary)" /> Kênh thu thập
                                </button>
                                <button
                                    type="button"
                                    onClick={() => setImportOpen(true)}
                                    className="inline-flex items-center gap-1.5 rounded-lg border border-(--crm-border) bg-(--crm-surface) px-3 py-2 text-xs font-semibold text-(--crm-text) hover:bg-(--crm-surface-hover) shadow-xs"
                                >
                                    <FileSpreadsheet size={14} className="text-emerald-600" /> Nhập Excel/CSV
                                </button>
                            </>
                        )}
                        <button
                            type="button"
                            onClick={() => navigate("/leads/new")}
                            className="crm-btn crm-btn--primary"
                        >
                            <Plus size={16} /> Thêm Lead
                        </button>
                    </div>
                }
            />

            <div className="crm-board">
                <div className="crm-toolbar crm-toolbar--board">
                    <label className="crm-search">
                        <Search size={16} className="mr-2 shrink-0 text-(--crm-text-muted)" />
                        <input
                            type="search"
                            value={search}
                            onChange={(event) => {
                                const nextParams = new URLSearchParams(searchParams);
                                if (event.target.value) nextParams.set("search", event.target.value);
                                else nextParams.delete("search");
                                setSearchParams(nextParams, { replace: true });
                                setPage(0);
                            }}
                            placeholder="Tìm theo tên, email, SĐT..."
                            className="w-full text-sm outline-none placeholder:text-(--crm-text-muted)"
                        />
                    </label>

                    <select
                        aria-label="Lọc theo trạng thái"
                        value={status}
                        onChange={(event) => { setStatus(event.target.value as LeadStatus | ""); setPage(0); }}
                        className="crm-filter-chip"
                    >
                        <option value="">Tất cả trạng thái</option>
                        {LEAD_STATUS_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                    </select>

                    <select
                        aria-label="Lọc theo nguồn"
                        value={source}
                        onChange={(event) => { setSource(event.target.value as LeadSource | ""); setPage(0); }}
                        className="crm-filter-chip"
                    >
                        <option value="">Tất cả nguồn</option>
                        {LEAD_SOURCE_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                    </select>

                    <select
                        aria-label="Lọc theo mức ưu tiên AI"
                        value={aiPriorityFilter}
                        onChange={(event) => setAiPriorityFilter(event.target.value as LeadAiPriority | "")}
                        className="crm-filter-chip"
                    >
                        <option value="">Tất cả ưu tiên AI</option>
                        <option value="VERY_HIGH">AI: Rất cao (80–100)</option>
                        <option value="HIGH">AI: Cao (60–79)</option>
                        <option value="MEDIUM">AI: Trung bình (40–59)</option>
                        <option value="LOW">AI: Thấp (20–39)</option>
                        <option value="VERY_LOW">AI: Rất thấp (0–19)</option>
                    </select>

                    <button
                        type="button"
                        aria-label="Tải lại danh sách"
                        onClick={() => setRefreshKey((value) => value + 1)}
                        className="crm-icon-btn ml-auto"
                    >
                        <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
                    </button>
                </div>

                {error ? (
                    <div className="p-5">
                        <Alert
                            severity="error"
                            action={<button type="button" className="font-medium" onClick={() => setRefreshKey((value) => value + 1)}>Thử lại</button>}
                        >
                            {error}
                        </Alert>
                    </div>
                ) : loading ? (
                    <div className="flex min-h-72 items-center justify-center"><CircularProgress size={32} /></div>
                ) : (
                    <LeadTable
                        leads={visibleLeads}
                        aiScores={aiScores}
                        sortByAi={sortByAi}
                        onToggleSortByAi={() =>
                            setSortByAi((prev) => (prev === "desc" ? "asc" : prev === "asc" ? "none" : "desc"))
                        }
                        onView={(lead) => navigate(`/leads/${lead.id}`)}
                        onEdit={(lead) => navigate(`/leads/${lead.id}/edit`)}
                        onDelete={setLeadToDelete}
                        onConvert={setLeadToConvert}
                    />
                )}

                {!error && !loading && (
                    <div className="crm-pagination">
                        <div className="flex items-center gap-3 text-xs text-(--crm-text-secondary)">
                            <span>Hiển thị {from}–{to} trong tổng số {result.totalElements} Lead</span>
                            <select
                                aria-label="Số Lead mỗi trang"
                                value={pageSize}
                                onChange={(event) => { setPageSize(Number(event.target.value)); setPage(0); }}
                                className="rounded border border-(--crm-border) px-2 py-1 outline-none"
                            >
                                {[10, 20, 50].map((size) => <option key={size} value={size}>{size}/trang</option>)}
                            </select>
                        </div>
                        <div className="flex items-center gap-1">
                            <button type="button" disabled={page === 0} onClick={() => setPage((value) => value - 1)} className="rounded border border-(--crm-border) px-3 py-1.5 text-xs text-(--crm-text-secondary) disabled:cursor-not-allowed disabled:text-(--crm-text-disabled)">Trước</button>
                            {pageNumbers.map((pageNumber) => (
                                <button
                                    type="button"
                                    key={pageNumber}
                                    onClick={() => setPage(pageNumber)}
                                    className={`rounded px-3 py-1.5 text-xs ${pageNumber === page ? "bg-(--crm-primary) text-(--crm-on-primary)" : "border border-(--crm-border) text-(--crm-text-secondary)"}`}
                                >
                                    {pageNumber + 1}
                                </button>
                            ))}
                            <button type="button" disabled={page + 1 >= result.totalPages} onClick={() => setPage((value) => value + 1)} className="rounded border border-(--crm-border) px-3 py-1.5 text-xs text-(--crm-text-secondary) disabled:cursor-not-allowed disabled:text-(--crm-text-disabled)">Sau</button>
                        </div>
                    </div>
                )}
            </div>

            <ConfirmDialog
                open={Boolean(leadToDelete)}
                title="Xóa Lead?"
                description={leadToDelete ? `Lead “${leadToDelete.firstName} ${leadToDelete.lastName}” sẽ bị xóa vĩnh viễn. Bạn có chắc chắn?` : ""}
                loading={deleting}
                onClose={() => setLeadToDelete(null)}
                onConfirm={handleDelete}
            />

            {!isSales && (
                <>
                    <LeadImportModal
                        open={importOpen}
                        onClose={() => setImportOpen(false)}
                        onSuccess={(count) => {
                            setMessage(`Đã import thành công ${count} Lead mới vào hệ thống!`);
                            setRefreshKey((k) => k + 1);
                        }}
                    />

                    <LeadChannelsModal
                        open={channelsOpen}
                        onClose={() => setChannelsOpen(false)}
                        onSuccess={(msg) => {
                            setMessage(msg);
                            setRefreshKey((k) => k + 1);
                        }}
                    />

                    <LeadAssignmentModal
                        open={assignmentOpen}
                        onClose={() => setAssignmentOpen(false)}
                        onSuccess={(msg) => {
                            setMessage(msg);
                            setRefreshKey((k) => k + 1);
                        }}
                    />
                </>
            )}

            <ConvertLeadModal
                open={Boolean(leadToConvert)}
                lead={leadToConvert}
                onClose={() => setLeadToConvert(null)}
                onSuccess={(res) => {
                    setMessage(`Chuyển đổi thành công! Đã tạo khách hàng "${res.customerName}".`);
                    setRefreshKey((k) => k + 1);
                }}
            />

            <Snackbar open={Boolean(message)} autoHideDuration={4000} onClose={() => setMessage("")} message={message} />
        </div>
    );
}
