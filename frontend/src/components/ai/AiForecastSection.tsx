import { Alert, Skeleton } from "@mui/material";
import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { aiService, getAiErrorMessage } from "../../services/aiService";
import type { LeadAiPriority, LeadAiRankingResponse } from "../../types/ai";
import { LEAD_PRIORITY_META } from "../../utils/aiMeta";
import { LeadPriorityBadge } from "./PriorityBadge";

const PRIORITY_ORDER: LeadAiPriority[] = ["VERY_HIGH", "HIGH", "MEDIUM", "LOW", "VERY_LOW"];

export default function AiForecastSection() {
    const navigate = useNavigate();
    const [leadRanking, setLeadRanking] = useState<LeadAiRankingResponse | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [refreshKey, setRefreshKey] = useState(0);

    useEffect(() => {
        let active = true;
        const load = async () => {
            try {
                const rankingData = await aiService.getLeadRanking({ page: 0, size: 5 });
                if (!active) return;
                setLeadRanking(rankingData);
                setError("");
            } catch (err) {
                if (active) setError(getAiErrorMessage(err));
            } finally {
                if (active) setLoading(false);
            }
        };
        void load();
        return () => {
            active = false;
        };
    }, [refreshKey]);

    const priorityChartData = PRIORITY_ORDER.map((key) => ({
        key,
        name: LEAD_PRIORITY_META[key].label,
        count: leadRanking?.priorityDistribution?.[key] ?? 0,
        color: LEAD_PRIORITY_META[key].barColor,
    }));

    const dist = leadRanking?.priorityDistribution;
    const highCount = (dist?.VERY_HIGH ?? 0) + (dist?.HIGH ?? 0);
    const mediumCount = dist?.MEDIUM ?? 0;
    const lowCount = (dist?.LOW ?? 0) + (dist?.VERY_LOW ?? 0);

    return (
        <section className="crm-widget--full space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                    <h2 className="text-base font-semibold text-(--crm-heading)">
                        Phân tích & Xếp hạng tiềm năng Lead
                    </h2>
                    <p className="text-xs text-(--crm-text-secondary)">
                        Phân bố mức độ ưu tiên và danh sách Lead có khả năng chuyển đổi cao nhất trong 30 ngày
                    </p>
                </div>
                <div className="flex items-center gap-2">
                    <button
                        type="button"
                        onClick={() => setRefreshKey((k) => k + 1)}
                        disabled={loading}
                        className="crm-btn crm-btn--secondary text-xs"
                    >
                        <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Làm mới
                    </button>
                </div>
            </div>

            {loading ? (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
                    {Array.from({ length: 4 }, (_, i) => (
                        <Skeleton key={i} variant="rounded" height={96} />
                    ))}
                </div>
            ) : error ? (
                <Alert
                    severity="warning"
                    action={
                        <button type="button" onClick={() => setRefreshKey((k) => k + 1)} className="text-xs font-semibold underline">
                            Thử lại
                        </button>
                    }
                >
                    {error}
                </Alert>
            ) : leadRanking ? (
                <>
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                        <div className="crm-kpi">
                            <p className="crm-kpi__label">Lead đang chăm sóc</p>
                            <p className="crm-kpi__value tabular-nums">{leadRanking.totalElements}</p>
                        </div>
                        <div className="crm-kpi">
                            <p className="crm-kpi__label">Ưu tiên Rất cao & Cao</p>
                            <p className="crm-kpi__value tabular-nums text-emerald-700 dark:text-emerald-400">{highCount}</p>
                        </div>
                        <div className="crm-kpi">
                            <p className="crm-kpi__label">Ưu tiên Trung bình</p>
                            <p className="crm-kpi__value tabular-nums text-amber-700 dark:text-amber-400">{mediumCount}</p>
                        </div>
                        <div className="crm-kpi">
                            <p className="crm-kpi__label">Ưu tiên Thấp & Rất thấp</p>
                            <p className="crm-kpi__value tabular-nums">{lowCount}</p>
                        </div>
                    </div>

                    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                        <div className="crm-card crm-card__body">
                            <h3 className="text-sm font-semibold text-(--crm-heading)">
                                Phân bố mức độ ưu tiên Lead
                            </h3>
                            <div className="mt-4 h-60">
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart data={priorityChartData}>
                                        <CartesianGrid strokeDasharray="3 3" stroke="var(--crm-border-subtle)" />
                                        <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                                        <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                                        <Tooltip />
                                        <Bar dataKey="count" name="Số lượng Lead" radius={[6, 6, 0, 0]}>
                                            {priorityChartData.map((entry) => (
                                                <Cell key={entry.key} fill={entry.color} />
                                            ))}
                                        </Bar>
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                        </div>

                        <div className="crm-card crm-card__body">
                            <h3 className="text-sm font-semibold text-(--crm-heading)">
                                Top Lead tiềm năng chuyển đổi cao nhất
                            </h3>
                            {leadRanking.content.length === 0 ? (
                                <p className="mt-3 text-sm text-(--crm-text-muted)">Chưa có Lead đang chăm sóc.</p>
                            ) : (
                                <div className="mt-3 divide-y divide-(--crm-border-subtle)">
                                    {leadRanking.content.map((item) => (
                                        <button
                                            key={item.leadId}
                                            type="button"
                                            onClick={() => navigate(`/leads/${item.leadId}`)}
                                            className="flex w-full items-center justify-between gap-3 py-2.5 text-left hover:bg-(--crm-surface-subtle) rounded px-2 -mx-2 transition"
                                        >
                                            <div className="min-w-0">
                                                <p className="truncate text-sm font-medium text-(--crm-heading)">{item.fullName}</p>
                                                <p className="truncate text-xs text-(--crm-text-secondary)">
                                                    {item.company || "Khách hàng cá nhân"} · {item.status}
                                                </p>
                                            </div>
                                            <div className="flex shrink-0 items-center gap-2.5">
                                                <span className="w-24 text-right text-sm font-semibold tabular-nums text-(--crm-primary)">
                                                    {item.score}/100 ({Math.round(item.conversionProbability * 100)}%)
                                                </span>
                                                <LeadPriorityBadge priority={item.priority} />
                                            </div>
                                        </button>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                </>
            ) : null}
        </section>
    );
}
