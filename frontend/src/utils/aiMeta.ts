import type { LeadAiPriority } from "../types/ai";

export const LEAD_PRIORITY_META: Record<
    LeadAiPriority,
    { label: string; badgeClass: string; barColor: string }
> = {
    VERY_HIGH: {
        label: "Rất cao",
        badgeClass: "bg-emerald-100 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/70",
        barColor: "#059669",
    },
    HIGH: {
        label: "Cao",
        badgeClass: "bg-sky-100 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800/70",
        barColor: "#0284c7",
    },
    MEDIUM: {
        label: "Trung bình",
        badgeClass: "bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/70",
        barColor: "#d97706",
    },
    LOW: {
        label: "Thấp",
        badgeClass: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
        barColor: "#64748b",
    },
    VERY_LOW: {
        label: "Rất thấp",
        badgeClass: "bg-rose-100 text-rose-800 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/70",
        barColor: "#e11d48",
    },
};
