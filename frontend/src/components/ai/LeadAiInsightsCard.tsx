import { Alert, Skeleton } from "@mui/material";
import { ArrowDownRight, ArrowUpRight, CalendarClock, Mail, Pencil, PhoneCall, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { aiService, getAiErrorMessage } from "../../services/aiService";
import { useAuthStore } from "../../stores/authStore";
import type { LeadAiPrediction } from "../../types/ai";
import type { Lead } from "../../types/lead";
import { LeadPriorityBadge } from "./PriorityBadge";

interface LeadAiInsightsCardProps {
    lead: Lead;
}

const dateTimeFormatter = new Intl.DateTimeFormat("vi-VN", {
    dateStyle: "short",
    timeStyle: "short",
});

export default function LeadAiInsightsCard({ lead }: LeadAiInsightsCardProps) {
    const navigate = useNavigate();
    const role = useAuthStore((state) => state.user?.role);
    const canViewAi = role === "ADMIN" || role === "MANAGER" || role === "SALES";

    const isTerminal = lead.status === "CONVERTED" || lead.status === "LOST";
    const [prediction, setPrediction] = useState<LeadAiPrediction | null>(null);
    const [loading, setLoading] = useState(canViewAi && !isTerminal);
    const [refreshing, setRefreshing] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        if (!canViewAi || isTerminal) return;
        let active = true;
        const load = async () => {
            try {
                const data = await aiService.getLeadScore(lead.id);
                if (active) {
                    setPrediction(data);
                    setError("");
                }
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
    }, [canViewAi, isTerminal, lead.id, lead.status, lead.updatedAt]);

    if (!canViewAi) return null;

    if (isTerminal) {
        return (
            <section className="mt-5 crm-detail-card crm-detail-card__body">
                <div className="flex items-center justify-between gap-3">
                    <h3 className="font-semibold text-(--crm-heading)">Phân tích tiềm năng khách hàng</h3>
                    <span className="text-xs text-(--crm-text-muted)">
                        {lead.status === "CONVERTED" ? "Lead đã chuyển đổi" : "Lead đã đóng (LOST)"}
                    </span>
                </div>
                <p className="mt-2 text-sm text-(--crm-text-secondary)">
                    Dự đoán xác suất chuyển đổi trong 30 ngày chỉ áp dụng cho các Lead đang được chăm sóc.
                </p>
            </section>
        );
    }

    const handleRefresh = async () => {
        setRefreshing(true);
        setError("");
        try {
            const data = await aiService.predictLead(lead.id, true);
            setPrediction(data);
        } catch (err) {
            setError(getAiErrorMessage(err));
        } finally {
            setRefreshing(false);
        }
    };

    const positiveFactors = (prediction?.explanations ?? []).filter((e) => e.impactDirection === "POSITIVE");
    const negativeFactors = (prediction?.explanations ?? []).filter((e) => e.impactDirection === "NEGATIVE");

    return (
        <section className="mt-5 crm-detail-card">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-(--crm-border-subtle) px-6 py-4">
                <h3 className="font-semibold text-(--crm-heading)">Phân tích tiềm năng khách hàng</h3>
                <div className="flex items-center gap-2">
                    <button
                        type="button"
                        disabled={loading || refreshing}
                        onClick={() => void handleRefresh()}
                        className="crm-btn crm-btn--secondary text-xs"
                    >
                        <RefreshCw size={14} className={refreshing ? "animate-spin" : ""} />
                        {refreshing ? "Đang phân tích..." : "Cập nhật phân tích"}
                    </button>
                </div>
            </div>

            <div className="crm-detail-card__body">
                {loading ? (
                    <div className="space-y-3">
                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                            <Skeleton variant="rounded" height={76} />
                            <Skeleton variant="rounded" height={76} />
                            <Skeleton variant="rounded" height={76} />
                        </div>
                        <Skeleton variant="rounded" height={96} />
                    </div>
                ) : error ? (
                    <Alert
                        severity="warning"
                        action={
                            <button type="button" onClick={() => void handleRefresh()} className="text-xs font-semibold underline">
                                Thử lại
                            </button>
                        }
                    >
                        {error}
                    </Alert>
                ) : prediction ? (
                    <div className="space-y-5">
                        {/* Key metrics */}
                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                            <div className="rounded-lg border border-(--crm-border-subtle) bg-(--crm-surface-subtle) p-4">
                                <p className="crm-property__label">Điểm tiềm năng (AI Score)</p>
                                <p className="mt-1.5 text-2xl font-bold tabular-nums text-(--crm-heading)">
                                    {prediction.score}
                                    <span className="ml-1 text-sm font-normal text-(--crm-text-muted)">/100</span>
                                </p>
                            </div>

                            <div className="rounded-lg border border-(--crm-border-subtle) bg-(--crm-surface-subtle) p-4">
                                <p className="crm-property__label">Xác suất chuyển đổi ({prediction.predictionHorizonDays} ngày)</p>
                                <p className="mt-1.5 text-2xl font-bold tabular-nums text-(--crm-primary)">
                                    {(prediction.conversionProbability * 100).toFixed(1)}%
                                </p>
                            </div>

                            <div className="rounded-lg border border-(--crm-border-subtle) bg-(--crm-surface-subtle) p-4">
                                <p className="crm-property__label">Mức độ ưu tiên</p>
                                <div className="mt-2 flex items-center gap-2">
                                    <LeadPriorityBadge priority={prediction.priority} />
                                    <span className="text-xs text-(--crm-text-muted)">
                                        {dateTimeFormatter.format(new Date(prediction.predictedAt))}
                                    </span>
                                </div>
                            </div>
                        </div>

                        {/* Explainable AI Factors */}
                        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                            <div className="rounded-lg border border-(--crm-border-subtle) p-4">
                                <h4 className="text-xs font-semibold uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
                                    Yếu tố tác động tích cực
                                </h4>
                                {positiveFactors.length === 0 ? (
                                    <p className="mt-2 text-xs text-(--crm-text-muted)">Chưa ghi nhận yếu tố nổi bật.</p>
                                ) : (
                                    <ul className="mt-2.5 space-y-2">
                                        {positiveFactors.map((item) => (
                                            <li key={item.featureName} className="flex items-start gap-2 text-sm">
                                                <ArrowUpRight size={16} className="mt-0.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                                                <div className="min-w-0">
                                                    <span className="font-medium text-(--crm-heading)">{item.displayName}:</span>{" "}
                                                    <span className="text-(--crm-text-secondary)">{String(item.featureValue)}</span>
                                                </div>
                                            </li>
                                        ))}
                                    </ul>
                                )}
                            </div>

                            <div className="rounded-lg border border-(--crm-border-subtle) p-4">
                                <h4 className="text-xs font-semibold uppercase tracking-wide text-rose-700 dark:text-rose-400">
                                    Yếu tố cần cải thiện
                                </h4>
                                {negativeFactors.length === 0 ? (
                                    <p className="mt-2 text-xs text-(--crm-text-muted)">Không có yếu tố kéo giảm điểm đáng kể.</p>
                                ) : (
                                    <ul className="mt-2.5 space-y-2">
                                        {negativeFactors.map((item) => (
                                            <li key={item.featureName} className="flex items-start gap-2 text-sm">
                                                <ArrowDownRight size={16} className="mt-0.5 shrink-0 text-rose-600 dark:text-rose-400" />
                                                <div className="min-w-0">
                                                    <span className="font-medium text-(--crm-heading)">{item.displayName}:</span>{" "}
                                                    <span className="text-(--crm-text-secondary)">{String(item.featureValue)}</span>
                                                </div>
                                            </li>
                                        ))}
                                    </ul>
                                )}
                            </div>
                        </div>

                        {/* Recommended Next Actions (Business rules paired with ML output) */}
                        <div className="rounded-lg border border-(--crm-border-subtle) bg-(--crm-surface-subtle) p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                                <h4 className="text-xs font-semibold uppercase tracking-wide text-(--crm-text-secondary)">
                                    Gợi ý hành động tiếp theo
                                </h4>
                                <div className="flex flex-wrap gap-2">
                                    <button
                                        type="button"
                                        onClick={() => navigate(`/reminders/new?entityType=LEAD&entityId=${lead.id}`)}
                                        className="inline-flex items-center gap-1 rounded-md border border-(--crm-border) bg-(--crm-surface) px-2.5 py-1 text-xs font-medium text-(--crm-heading) hover:bg-(--crm-surface-hover)"
                                    >
                                        <CalendarClock size={13} /> Đặt lịch tư vấn
                                    </button>
                                    {lead.phone && (
                                        <a
                                            href={`tel:${lead.phone}`}
                                            className="inline-flex items-center gap-1 rounded-md border border-(--crm-border) bg-(--crm-surface) px-2.5 py-1 text-xs font-medium text-(--crm-heading) hover:bg-(--crm-surface-hover)"
                                        >
                                            <PhoneCall size={13} /> Gọi điện
                                        </a>
                                    )}
                                    {lead.email && (
                                        <a
                                            href={`mailto:${lead.email}`}
                                            className="inline-flex items-center gap-1 rounded-md border border-(--crm-border) bg-(--crm-surface) px-2.5 py-1 text-xs font-medium text-(--crm-heading) hover:bg-(--crm-surface-hover)"
                                        >
                                            <Mail size={13} /> Gửi email
                                        </a>
                                    )}
                                    <button
                                        type="button"
                                        onClick={() => navigate(`/leads/${lead.id}/edit`)}
                                        className="inline-flex items-center gap-1 rounded-md border border-(--crm-border) bg-(--crm-surface) px-2.5 py-1 text-xs font-medium text-(--crm-heading) hover:bg-(--crm-surface-hover)"
                                    >
                                        <Pencil size={13} /> Cập nhật nhu cầu
                                    </button>
                                </div>
                            </div>
                            <ul className="mt-2.5 list-none space-y-1.5 pl-0 text-sm text-(--crm-text)">
                                {prediction.recommendedActions.map((action) => (
                                    <li key={action}>{action}</li>
                                ))}
                            </ul>
                        </div>
                    </div>
                ) : null}
            </div>
        </section>
    );
}
