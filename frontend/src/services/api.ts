import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from "axios";

interface ApiAuthHandlers {
    getToken: () => string | null;
    onRefreshToken?: () => Promise<string | null>;
    onUnauthorized: () => void;
}

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
    _retry?: boolean;
}

export class ApiError extends Error {
    readonly status: number;
    constructor(message: string, status: number) {
        super(message);
        this.name = "ApiError";
        this.status = status;
    }
}

export const hasConfiguredApi = import.meta.env.VITE_API_BASE_URL !== undefined;
let authHandlers: ApiAuthHandlers | null = null;

export function configureApiAuth(handlers: ApiAuthHandlers) {
    authHandlers = handlers;
}

function configureErrors(client: AxiosInstance, protectedRequests: boolean) {
    client.interceptors.response.use((response) => response, async (error: unknown) => {
        if (!axios.isAxiosError(error)) return Promise.reject(error);
        const status = error.response?.status ?? 0;
        const originalConfig = error.config as RetryableRequestConfig | undefined;
        const sentToken = originalConfig?.headers.get("Authorization");
        const currentToken = authHandlers?.getToken();
        // Attempt transparent token refresh once before logging out on 401.
        if (protectedRequests && status === 401 && originalConfig && !originalConfig._retry && currentToken && sentToken === `Bearer ${currentToken}`) {
            originalConfig._retry = true;
            if (authHandlers?.onRefreshToken) {
                const refreshed = await authHandlers.onRefreshToken();
                if (refreshed) {
                    originalConfig.headers.set("Authorization", `Bearer ${refreshed}`);
                    return client.request(originalConfig);
                }
            }
            // Only log out if the session token hasn't already changed since this request started.
            if (authHandlers?.getToken() === currentToken) {
                authHandlers?.onUnauthorized();
            }
        }
        const body: unknown = error.response?.data;
        const serverMessage = typeof body === "object" && body !== null
            ? ("message" in body && typeof (body as Record<string, unknown>).message === "string" && ((body as Record<string, unknown>).message as string).trim()
                ? ((body as Record<string, unknown>).message as string)
                : "detail" in body && typeof (body as Record<string, unknown>).detail === "string" && ((body as Record<string, unknown>).detail as string).trim()
                    ? ((body as Record<string, unknown>).detail as string)
                    : "error" in body && typeof (body as Record<string, unknown>).error === "string" && ((body as Record<string, unknown>).error as string).trim()
                        ? ((body as Record<string, unknown>).error as string)
                        : null)
            : null;

        const message = serverMessage
            ?? (status === 0
                ? error.code === "ECONNABORTED"
                    ? "Máy chủ phản hồi quá lâu. Vui lòng thử lại."
                    : "Không kết nối được server. Kiểm tra kết nối, địa chỉ Auth Service và cấu hình CORS."
                : status === 401
                    ? "Phiên đăng nhập không hợp lệ. Vui lòng đăng nhập lại."
                    : `Yêu cầu thất bại (${status}). Vui lòng thử lại.`);
        return Promise.reject(new ApiError(message, status));
    });
}

const api = axios.create({
    baseURL: import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8080/api/v1",
    timeout: 10000,
});
api.interceptors.request.use((config) => {
    const token = authHandlers?.getToken();
    if (token) config.headers.set("Authorization", `Bearer ${token}`);
    return config;
});
configureErrors(api, true);

const PUBLIC_AUTH_PATHS = [
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
    "/api/v1/auth/refresh",
    "/api/v1/setup/",
    "/api/v1/invitations/",
];

// Auth routes through API Gateway (or same-origin Nginx proxy when VITE_AUTH_API_BASE_URL is empty).
// Public login/register requests must not carry a stale Authorization header.
export const authApi = axios.create({
    baseURL: import.meta.env.VITE_AUTH_API_BASE_URL ?? "",
    timeout: 25000,
});
authApi.interceptors.request.use((config) => {
    const url = config.url ?? "";
    const isPublicAuth = PUBLIC_AUTH_PATHS.some((path) => url.startsWith(path));
    if (!isPublicAuth) {
        const token = authHandlers?.getToken();
        if (token) config.headers.set("Authorization", `Bearer ${token}`);
    }
    return config;
});
configureErrors(authApi, false);

export default api;
