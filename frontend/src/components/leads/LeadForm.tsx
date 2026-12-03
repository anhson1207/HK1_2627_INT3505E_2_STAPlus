import { useEffect, useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { Alert, Button, CircularProgress, MenuItem, TextField } from "@mui/material";

import { leadSchema, type LeadFormData } from "../../utils/leadSchema";

import { zodResolver } from "@hookform/resolvers/zod";
import { LEAD_SOURCE_OPTIONS, LEAD_STATUS_OPTIONS } from "../../utils/constants";
import { leadService, type SalesRepresentativeOption } from "../../services/leadService";
import { useAuthStore } from "../../stores/authStore";

interface LeadFormProps {
    onSubmit: (data: LeadFormData) => void | Promise<void>;
    onCancel: () => void;
    initialData?: Partial<LeadFormData>;
    submitLabel?: string;
    serverError?: string;
}

export default function LeadForm({
    onSubmit,
    onCancel,
    initialData,
    submitLabel = "Lưu Lead",
    serverError,
}: LeadFormProps) {
    const user = useAuthStore((state) => state.user);
    const isSales = user?.role === "SALES";
    const [salesReps, setSalesReps] = useState<SalesRepresentativeOption[]>([]);

    useEffect(() => {
        if (isSales) return;
        let active = true;
        void leadService.getSalesRepresentatives().then((list) => {
            if (active) setSalesReps(list);
        });
        return () => {
            active = false;
        };
    }, [isSales]);

    const {
        control,
        handleSubmit,
        formState: { errors, isSubmitting },
    } = useForm<LeadFormData>({
        resolver: zodResolver(leadSchema),
        defaultValues: {
            firstName: initialData?.firstName ?? "",
            lastName: initialData?.lastName ?? "",
            email: initialData?.email ?? "",
            phone: initialData?.phone ?? "",
            company: initialData?.company ?? "",
            source: initialData?.source ?? "WEBSITE",
            status: initialData?.status ?? "NEW",
            ownerName: initialData?.ownerName ?? (isSales ? user?.fullName ?? "" : ""),
            notes: initialData?.notes ?? "",
        },
    });

    return (
        <form onSubmit={handleSubmit(onSubmit)} className="crm-form">
            {serverError && <Alert severity="error">{serverError}</Alert>}

            <div className="crm-form-grid">
                <Controller
                    name="firstName"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            label="Họ"
                            fullWidth
                            error={!!errors.firstName}
                            helperText={errors.firstName?.message}
                            autoComplete="given-name"
                            disabled={isSubmitting}
                        />
                    )}
                />

                <Controller
                    name="lastName"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            label="Tên"
                            fullWidth
                            error={!!errors.lastName}
                            helperText={errors.lastName?.message}
                            autoComplete="family-name"
                            disabled={isSubmitting}
                        />
                    )}
                />

                <Controller
                    name="email"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            label="Email"
                            type="email"
                            fullWidth
                            error={!!errors.email}
                            helperText={errors.email?.message}
                            autoComplete="email"
                            disabled={isSubmitting}
                        />
                    )}
                />

                <Controller
                    name="phone"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            label="Số điện thoại"
                            fullWidth
                            error={!!errors.phone}
                            helperText={errors.phone?.message}
                            autoComplete="tel"
                            disabled={isSubmitting}
                        />
                    )}
                />

                <Controller
                    name="company"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            label="Công ty"
                            fullWidth
                            error={!!errors.company}
                            helperText={errors.company?.message}
                            autoComplete="organization"
                            disabled={isSubmitting}
                        />
                    )}
                />

                {!isSales ? (
                    <Controller
                        name="ownerName"
                        control={control}
                        render={({ field }) => (
                            <TextField
                                {...field}
                                select
                                label="Người phụ trách"
                                fullWidth
                                error={!!errors.ownerName}
                                helperText={errors.ownerName?.message || "Chọn người phụ trách hoặc để trống để hệ thống tự động phân bổ"}
                                disabled={isSubmitting}
                            >
                                <MenuItem value="">
                                    <em>Chưa phân công (Tự động phân bổ)</em>
                                </MenuItem>
                                {field.value && !salesReps.some((s) => s.name === field.value) && (
                                    <MenuItem value={field.value}>{field.value}</MenuItem>
                                )}
                                {salesReps.map((sales) => (
                                    <MenuItem key={sales.id} value={sales.name}>
                                        {sales.name} ({sales.email})
                                    </MenuItem>
                                ))}
                            </TextField>
                        )}
                    />
                ) : (
                    <TextField
                        label="Người phụ trách"
                        value={user?.fullName || `Nhân viên Kinh doanh (Sales #${user?.id || 1919})`}
                        fullWidth
                        disabled
                        helperText="Lead do bạn tạo sẽ tự động được gán cho chính bạn phụ trách"
                    />
                )}

                <Controller
                    name="source"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            select
                            label="Nguồn Lead"
                            fullWidth
                            disabled={isSubmitting}
                            error={!!errors.source}
                            helperText={errors.source?.message}
                        >
                            {LEAD_SOURCE_OPTIONS.map((option) => (
                                <MenuItem key={option.value} value={option.value}>
                                    {option.label}
                                </MenuItem>
                            ))}
                        </TextField>
                    )}
                />

                <Controller
                    name="status"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            select
                            label="Trạng thái"
                            fullWidth
                            disabled={isSubmitting}
                            error={!!errors.status}
                            helperText={errors.status?.message}
                        >
                            {LEAD_STATUS_OPTIONS.map((option) => (
                                <MenuItem key={option.value} value={option.value}>
                                    {option.label}
                                </MenuItem>
                            ))}
                        </TextField>
                    )}
                />

                <Controller
                    name="notes"
                    control={control}
                    render={({ field }) => (
                        <TextField
                            {...field}
                            label="Ghi chú / Nhu cầu & Ngân sách"
                            placeholder="Ví dụ: Nhu cầu mua 20 laptop văn phòng, ngân sách dự kiến 400 triệu..."
                            multiline
                            minRows={3}
                            fullWidth
                            className="crm-field--full"
                            disabled={isSubmitting}
                            error={!!errors.notes}
                            helperText={errors.notes?.message}
                        />
                    )}
                />
            </div>

            <div className="crm-form-footer">
                <Button variant="outlined" onClick={onCancel} disabled={isSubmitting}>
                    Hủy
                </Button>

                <Button
                    type="submit"
                    variant="contained"
                    disabled={isSubmitting}
                    startIcon={isSubmitting ? <CircularProgress size={16} color="inherit" /> : undefined}
                >
                    {isSubmitting ? "Đang lưu..." : submitLabel}
                </Button>
            </div>
        </form>
    );
}
