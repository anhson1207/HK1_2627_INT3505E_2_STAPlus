import { zodResolver } from "@hookform/resolvers/zod";
import { Alert, Button, CircularProgress, MenuItem, TextField } from "@mui/material";
import { Controller, useForm } from "react-hook-form";
import { useEffect, useState } from "react";

import { customerService, getCustomerErrorMessage } from "../../services/customerService";
import { ticketService, type SupportAgentOption } from "../../services/ticketService";
import { useAuthStore } from "../../stores/authStore";
import type { Customer } from "../../types/customer";
import { ticketSchema, type TicketFormData } from "../../utils/ticketSchema";
import { TICKET_PRIORITY_OPTIONS, TICKET_STATUS_OPTIONS } from "../../utils/ticketOptions";

interface TicketFormProps {
    onSubmit: (data: TicketFormData) => void | Promise<void>;
    onCancel: () => void;
    initialData?: Partial<TicketFormData>;
    submitLabel?: string;
    serverError?: string;
}

export default function TicketForm({ onSubmit, onCancel, initialData, submitLabel = "Lưu Ticket", serverError }: TicketFormProps) {
    const user = useAuthStore((state) => state.user);
    const canAssign = user?.role === "ADMIN" || user?.role === "MANAGER" || user?.role === "SALES";

    const [customers, setCustomers] = useState<Customer[]>([]);
    const [loadingCustomers, setLoadingCustomers] = useState(true);
    const [customerError, setCustomerError] = useState("");
    const [supportAgents, setSupportAgents] = useState<SupportAgentOption[]>([]);
    const [loadingAgents, setLoadingAgents] = useState(canAssign);

    const { control, handleSubmit, setValue, formState: { errors, isSubmitting } } = useForm<TicketFormData>({
        resolver: zodResolver(ticketSchema),
        defaultValues: {
            subject: initialData?.subject ?? "",
            customerId: initialData?.customerId ?? 0,
            description: initialData?.description ?? "",
            priority: initialData?.priority ?? "MEDIUM",
            status: initialData?.status ?? "OPEN",
            supportId: initialData?.supportId ?? null,
            assignedTo: initialData?.assignedTo ?? "",
        },
    });

    useEffect(() => {
        let active = true;
        const loadCustomers = async () => {
            try {
                const response = await customerService.getCustomers(0, 100);
                let list = response.content;
                if (initialData?.customerId && !list.some((c) => c.id === initialData.customerId)) {
                    try {
                        const target = await customerService.getCustomerById(initialData.customerId);
                        list = [target, ...list];
                    } catch {
                        // ignore if not found
                    }
                }
                if (active) setCustomers(list);
            }
            catch (error) { if (active) setCustomerError(getCustomerErrorMessage(error)); }
            finally { if (active) setLoadingCustomers(false); }
        };
        void loadCustomers();
        return () => { active = false; };
    }, [initialData?.customerId]);

    useEffect(() => {
        if (!canAssign) return;
        let active = true;
        const loadAgents = async () => {
            try {
                const agents = await ticketService.getSupportAgents();
                if (active) setSupportAgents(agents);
            } catch {
                // Keep dropdown usable as Unassigned if user directory fails
            } finally {
                if (active) setLoadingAgents(false);
            }
        };
        void loadAgents();
        return () => { active = false; };
    }, [canAssign]);

    return (
        <form onSubmit={handleSubmit(onSubmit)} className="crm-form">
            {(serverError || customerError) && <Alert severity="error">{serverError || customerError}</Alert>}
            <div className="crm-form-grid">
                <Controller name="subject" control={control} render={({ field }) => <TextField {...field} label="Tiêu đề" required fullWidth disabled={isSubmitting} error={!!errors.subject} helperText={errors.subject?.message} />} />
                <Controller name="customerId" control={control} render={({ field }) => <TextField {...field} value={field.value || ""} onChange={(event) => field.onChange(Number(event.target.value))} select label="Khách hàng" required fullWidth disabled={isSubmitting || loadingCustomers} error={!!errors.customerId} helperText={loadingCustomers ? "Đang tải khách hàng..." : errors.customerId?.message}>{customers.map((customer) => <MenuItem key={customer.id} value={customer.id}>{customer.name} — {customer.company}</MenuItem>)}</TextField>} />
                <Controller name="priority" control={control} render={({ field }) => <TextField {...field} select label="Mức ưu tiên" required fullWidth disabled={isSubmitting} error={!!errors.priority} helperText={errors.priority?.message}>{TICKET_PRIORITY_OPTIONS.map((option) => <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>)}</TextField>} />
                <Controller name="status" control={control} render={({ field }) => <TextField {...field} select label="Trạng thái" required fullWidth disabled={isSubmitting} error={!!errors.status} helperText={errors.status?.message}>{TICKET_STATUS_OPTIONS.map((option) => <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>)}</TextField>} />
                {canAssign && (
                    <Controller
                        name="supportId"
                        control={control}
                        render={({ field }) => (
                            <TextField
                                select
                                label="Phân công cho (Support)"
                                fullWidth
                                value={field.value ?? ""}
                                disabled={isSubmitting || loadingAgents}
                                error={!!errors.supportId}
                                helperText={loadingAgents ? "Đang tải danh sách nhân viên hỗ trợ..." : errors.supportId?.message}
                                onChange={(event) => {
                                    const val = event.target.value;
                                    if (!val) {
                                        field.onChange(null);
                                        setValue("assignedTo", "");
                                        return;
                                    }
                                    const id = Number(val);
                                    const found = supportAgents.find((a) => a.id === id);
                                    field.onChange(id);
                                    setValue("assignedTo", found?.name ?? "");
                                }}
                            >
                                <MenuItem value="">Chưa phân công</MenuItem>
                                {supportAgents.map((agent) => (
                                    <MenuItem key={agent.id} value={agent.id}>
                                        {agent.name} ({agent.email})
                                    </MenuItem>
                                ))}
                            </TextField>
                        )}
                    />
                )}
                <Controller name="description" control={control} render={({ field }) => <TextField {...field} label="Mô tả" required multiline minRows={4} fullWidth disabled={isSubmitting} error={!!errors.description} helperText={errors.description?.message} className="crm-field--full" />} />
            </div>
            <div className="crm-form-footer"><Button variant="outlined" onClick={onCancel} disabled={isSubmitting}>Hủy</Button><Button type="submit" variant="contained" disabled={isSubmitting || loadingCustomers || Boolean(customerError)} startIcon={isSubmitting ? <CircularProgress size={16} color="inherit" /> : undefined}>{isSubmitting ? "Đang lưu..." : submitLabel}</Button></div>
        </form>
    );

}

