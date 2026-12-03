import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import TicketForm from "../../components/tickets/TicketForm";
import { getTicketErrorMessage, ticketService } from "../../services/ticketService";
import { useAuthStore } from "../../stores/authStore";
import type { TicketFormData } from "../../utils/ticketSchema";

export default function TicketCreatePage() {
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const user = useAuthStore((state) => state.user);
    const [error, setError] = useState("");

    const customerIdParam = Number(searchParams.get("customerId"));
    const customerId = Number.isInteger(customerIdParam) && customerIdParam > 0 ? customerIdParam : undefined;
    const dealName = searchParams.get("dealName")?.trim() || "";
    const fallbackRoute = customerId ? `/customers/${customerId}` : user?.role === "SALES" ? "/deals" : "/tickets";

    const initialData: Partial<TicketFormData> | undefined =
        customerId || dealName
            ? {
                  ...(customerId ? { customerId } : {}),
                  ...(dealName
                      ? {
                            priority: "HIGH" as const,
                            description: `Bàn giao hỗ trợ triển khai cho Deal: ${dealName}`,
                        }
                      : {}),
              }
            : undefined;

    const handleSubmit = async (data: TicketFormData) => {
        setError("");
        try {
            await ticketService.createTicket(data);
            navigate(fallbackRoute, {
                replace: true,
                state: { message: "Tạo Ticket thành công" },
            });
        } catch (submitError) {
            setError(getTicketErrorMessage(submitError));
        }
    };

    return (
        <div className="max-w-5xl">
            <div className="mb-6">
                <h1 className="crm-page-title">Tạo Ticket</h1>
                <p className="crm-page-description">Ghi nhận yêu cầu hỗ trợ & bàn giao khách hàng cho bộ phận CSKH</p>
            </div>
            <div className="crm-card crm-card__body">
                <TicketForm
                    initialData={initialData}
                    onSubmit={handleSubmit}
                    onCancel={() => navigate(fallbackRoute)}
                    submitLabel="Tạo Ticket"
                    serverError={error}
                />
            </div>
        </div>
    );
}

