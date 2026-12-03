import { z } from "zod";

import { authApi, ApiError } from "./api";
import {
    USER_ROLES,
    type ForgotPasswordRequest,
    type ForgotPasswordResponse,
    type LoginRequest,
    type LoginResponse,
    type RegisterRequest,
    type RegisterResponse,
    type ResetPasswordRequest,
    type ResetPasswordResponse,
    type UserProfileResponse,
    type UpdateProfileRequest,
    type ChangePasswordData,
    type UserPreferencesData,
    type EmployeeRegisterData,
} from "../types/auth";

const loginResponseSchema = z.object({
    userId: z.number().optional(),
    username: z.string().trim().min(1),
    fullName: z.string().optional(),
    email: z.string().optional(),
    role: z.enum(USER_ROLES),
    status: z.enum(["PENDING", "ACTIVE", "DISABLED", "REJECTED", "INACTIVE"]).optional(),
    isOwner: z.boolean().optional(),
    companyName: z.string().optional(),
    token: z.string().trim().min(1),
    refreshToken: z.string().trim().min(1).optional(),
    message: z.string().default(""),
});

export const authService = {
    async login(data: LoginRequest): Promise<LoginResponse> {
        const identifier = data.username.trim();
        let raw: Record<string, unknown>;
        try {
            const response = await authApi.post<Record<string, unknown>>("/api/v1/auth/login", {
                email: identifier,
                password: data.password,
            });
            raw = response.data;
        } catch (error) {
            if (error instanceof ApiError) {
                const lower = error.message.toLowerCase();
                if (
                    error.status === 401
                    && (
                        lower.includes("invalid credentials")
                        || lower.includes("bad credentials")
                        || lower.includes("invalid password")
                        || lower.includes("phiên đăng nhập không hợp lệ")
                    )
                ) {
                    throw new ApiError("Mật khẩu không đúng. Vui lòng kiểm tra lại.", 401);
                }
                if (error.status === 404 && lower.includes("user not found")) {
                    throw new ApiError("Tài khoản không tồn tại trong hệ thống.", 404);
                }
            }
            throw error;
        }
        const result = loginResponseSchema.safeParse({
            ...raw,
            username: raw.username ?? identifier,
            token: raw.accessToken ?? raw.token,
            refreshToken: typeof raw.refreshToken === "string" && raw.refreshToken.trim() ? raw.refreshToken : undefined,
            role: raw.role ?? (raw.status === "PENDING" ? "UNASSIGNED" : undefined),
            userId: raw.userId ?? undefined,
            fullName: raw.fullName ?? undefined,
            email: raw.email ?? undefined,
            isOwner: raw.isOwner ?? undefined,
            companyName: raw.companyName ?? undefined,
            message: raw.message ?? "",
        });
        if (!result.success) {
            throw new Error("Phản hồi đăng nhập từ máy chủ không hợp lệ.", { cause: result.error });
        }
        return result.data;
    },

    async refreshAccessToken(refreshToken: string): Promise<string> {
        const { data } = await authApi.post<{ accessToken?: string; token?: string }>("/api/v1/auth/refresh", {
            refreshToken,
        });
        const newToken = data?.accessToken ?? data?.token;
        if (typeof newToken !== "string" || !newToken.trim()) {
            throw new ApiError("Không thể làm mới phiên đăng nhập.", 401);
        }
        return newToken;
    },

    async register(data: RegisterRequest): Promise<RegisterResponse> {
        const { data: raw } = await authApi.post<Partial<RegisterResponse>>("/api/v1/auth/register", {
            username: data.username.trim(), email: data.email.trim().toLowerCase(), password: data.password,
        });
        return { username: raw.username ?? data.username.trim(), role: raw.role ?? "UNASSIGNED", token: null,
            message: raw.message ?? "Đăng ký thành công, đang chờ phê duyệt." };
    },

    async registerEmployee(data: EmployeeRegisterData): Promise<RegisterResponse> {
        const email = data.email.trim().toLowerCase();
        const { data: raw } = await authApi.post<Partial<RegisterResponse>>("/api/v1/auth/register/employee", {
            fullName: data.fullName.trim(), email, password: data.password,
            confirmPassword: data.confirmPassword || data.password,
            invitationCode: data.invitationCode.trim().toUpperCase(),
        });
        return { username: raw.username ?? email.split("@")[0], role: "UNASSIGNED", status: "PENDING", token: null,
            message: raw.message ?? "Đăng ký tham gia thành công, đang chờ Quản trị viên duyệt" };
    },

    async forgotPassword(data: ForgotPasswordRequest): Promise<ForgotPasswordResponse> {
        await authApi.post("/api/v1/auth/forgot-password", { email: data.email.trim().toLowerCase() });
        return { message: "Mã OTP đã được gửi về email của bạn." };
    },

    async resetPassword(data: ResetPasswordRequest): Promise<ResetPasswordResponse> {
        const { data: response } = await authApi.post<{ message?: string }>("/api/v1/auth/reset-password", {
            email: data.email.trim().toLowerCase(), token: data.token.trim(), newPassword: data.newPassword,
        });
        return { message: response.message ?? "Đặt lại mật khẩu thành công." };
    },

    async getMe(): Promise<UserProfileResponse> {
        try {
            const { data } = await authApi.get<UserProfileResponse>("/api/v1/auth/me");
            return data;
        } catch (error) {
            if (error instanceof ApiError) throw error;
            throw new Error("Không thể tải thông tin tài khoản.", { cause: error });
        }
    },

    async updateProfile(payload: UpdateProfileRequest): Promise<UserProfileResponse> {
        try {
            const { data } = await authApi.put<UserProfileResponse>("/api/v1/auth/profile", payload);
            return data;
        } catch (error) {
            if (error instanceof ApiError) throw error;
            throw new Error("Không thể cập nhật hồ sơ cá nhân.", { cause: error });
        }
    },

    async changePassword(payload: ChangePasswordData): Promise<void> {
        try {
            await authApi.patch("/api/v1/auth/password", payload);
        } catch (error) {
            if (error instanceof ApiError) throw error;
            throw new Error("Không thể đổi mật khẩu.", { cause: error });
        }
    },

    async getPreferences(): Promise<UserPreferencesData> {
        try {
            const { data } = await authApi.get<UserPreferencesData>("/api/v1/auth/preferences");
            return data;
        } catch (error) {
            if (error instanceof ApiError) throw error;
            return {
                chatToast: true,
                chatSound: true,
                chatBrowser: false,
                chatGroupEvents: true,
                notifyLeadAssigned: true,
                notifyDealStage: true,
                notifyTicket: true,
                notifySystem: true,
                reminderBefore: "15m",
                themeMode: "light",
                tableDensity: "comfortable",
                sidebarCollapsed: false,
                dateFormat: "dd/MM/yyyy",
            };
        }
    },

    async updatePreferences(payload: Partial<UserPreferencesData>): Promise<UserPreferencesData> {
        try {
            const { data } = await authApi.put<UserPreferencesData>("/api/v1/auth/preferences", payload);
            return data;
        } catch (error) {
            if (error instanceof ApiError) throw error;
            throw new Error("Không thể lưu cấu hình.", { cause: error });
        }
    },
};
