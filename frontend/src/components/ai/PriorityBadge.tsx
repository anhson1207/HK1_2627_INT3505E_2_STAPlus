import type { LeadAiPriority } from "../../types/ai";
import { LEAD_PRIORITY_META } from "../../utils/aiMeta";

export function LeadPriorityBadge({ priority }: { priority: LeadAiPriority }) {
    const meta = LEAD_PRIORITY_META[priority] ?? LEAD_PRIORITY_META.MEDIUM;
    return (
        <span
            className={`inline-flex min-w-[84px] items-center justify-center whitespace-nowrap rounded-md border px-2 py-0.5 text-center text-xs font-semibold leading-tight ${meta.badgeClass}`}
        >
            {meta.label}
        </span>
    );
}
