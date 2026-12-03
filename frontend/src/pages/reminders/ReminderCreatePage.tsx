import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import ReminderForm from "../../components/reminders/ReminderForm";
import { reminderService } from "../../services/reminderService";
import { useAuthStore } from "../../stores/authStore";
import type { ReminderEntityType } from "../../types/reminder";
import type { ReminderFormData } from "../../utils/reminderSchema";

function getOffsetDateString(days: number): string {
    const d = new Date();
    d.setDate(d.getDate() + days);
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    return `${yyyy}-${mm}-${dd}`;
}

function resolveReturnPath(returnTo: string | null, entityType: ReminderEntityType, entityId: number): string {
    if (returnTo && returnTo.startsWith("/") && !returnTo.startsWith("//")) {
        return returnTo;
    }
    if (entityId > 0) {
        if (entityType === "LEAD") return `/leads/${entityId}`;
        if (entityType === "CUSTOMER") return `/customers/${entityId}`;
        if (entityType === "DEAL") return `/deals/${entityId}`;
    }
    return "/reminders";
}

function getBackLabel(returnPath: string): string {
    if (returnPath.startsWith("/tickets/")) return "Quay lại Ticket";
    if (returnPath.startsWith("/leads/")) return "Quay lại Lead";
    if (returnPath.startsWith("/customers/")) return "Quay lại Khách hàng";
    if (returnPath.startsWith("/deals/")) return "Quay lại Deal";
    if (returnPath === "/dashboard") return "Quay lại Trang chủ";
    return "Quay lại danh sách nhắc việc";
}

export default function ReminderCreatePage() {
    const navigate = useNavigate();
    const [params] = useSearchParams();
    const user = useAuthStore((state) => state.user);
    const [error, setError] = useState("");
    const queryType = params.get("entityType");
    const defaultType: ReminderEntityType = user?.role === "SUPPORT" ? "CUSTOMER" : "LEAD";
    const entityType: ReminderEntityType =
        queryType === "CUSTOMER" || queryType === "DEAL" || queryType === "LEAD" ? queryType : defaultType;
    const queryId = Number(params.get("entityId"));
    const entityId = Number.isInteger(queryId) && queryId > 0 ? queryId : 0;
    const queryDays = Number(params.get("days"));
    const dueDate = Number.isInteger(queryDays) && queryDays > 0 ? getOffsetDateString(queryDays) : "";
    const title = params.get("title")?.trim() || "";
    const ownerName = user?.fullName || "";
    const returnPath = resolveReturnPath(params.get("returnTo"), entityType, entityId);
    const backLabel = getBackLabel(returnPath);

    const submit = async (data: ReminderFormData) => {
        setError("");
        try {
            await reminderService.createReminder({ title: data.title, description: data.description, dueAt: new Date(`${data.dueDate}T${data.dueTime}:00`).toISOString(), entityType: data.entityType, entityId: data.entityId, ownerName: data.ownerName });
            navigate(returnPath, { replace: true, state: { message: "Đã tạo nhắc việc" } });
        } catch (submitError) { setError(submitError instanceof Error ? submitError.message : "Không thể tạo nhắc việc."); }
    };
    return (
        <div className="max-w-4xl">
            <div className="mb-4">
                <button
                    type="button"
                    onClick={() => navigate(returnPath)}
                    className="inline-flex items-center gap-2 text-sm text-(--crm-text-secondary) hover:text-(--crm-heading)"
                >
                    <ArrowLeft size={17} /> {backLabel}
                </button>
            </div>
            <div className="mb-6">
                <h1 className="crm-page-title">Tạo nhắc việc</h1>
                <p className="crm-page-description">Lên lịch follow-up cho Lead, khách hàng hoặc Deal</p>
            </div>
            <div className="crm-card crm-card__body">
                <ReminderForm
                    initialData={{ entityType, entityId, dueDate, title, ownerName }}
                    onSubmit={submit}
                    onCancel={() => navigate(returnPath)}
                    submitLabel="Tạo nhắc việc"
                    serverError={error}
                />
            </div>
        </div>
    );
}
