import api, { ApiError } from "./api";
import type {
    LeadAiPrediction,
    LeadAiRankingResponse,
} from "../types/ai";

export function getAiErrorMessage(error: unknown): string {
    if (error instanceof ApiError) {
        if (error.status === 503 || error.status === 502 || error.status === 0) {
            return "Dịch vụ phân tích Lead tạm thời không khả dụng. Các chức năng CRM chính vẫn hoạt động bình thường.";
        }
        if (error.status === 403) {
            return "Bạn không có quyền xem phân tích cho tài nguyên này.";
        }
        if (error.status === 409) {
            return error.message;
        }
        return error.message;
    }
    if (error instanceof Error) return error.message;
    return "Không thể tải phân tích Lead lúc này.";
}

export const aiService = {
    async predictLead(leadId: number, forceRefresh = false): Promise<LeadAiPrediction> {
        const { data } = await api.post<LeadAiPrediction>(
            `/ai/leads/${leadId}/predict`,
            undefined,
            { params: forceRefresh ? { forceRefresh: true } : undefined, timeout: 12000 },
        );
        return data;
    },

    async getLeadScore(leadId: number): Promise<LeadAiPrediction> {
        const { data } = await api.get<LeadAiPrediction>(`/ai/leads/${leadId}/score`, {
            timeout: 12000,
        });
        return data;
    },

    async getLeadRanking(params: {
        page?: number;
        size?: number;
        priority?: string;
        search?: string;
        sortDir?: "asc" | "desc";
    } = {}): Promise<LeadAiRankingResponse> {
        const { data } = await api.get<LeadAiRankingResponse>("/ai/leads/ranking", {
            params: {
                page: params.page ?? 0,
                size: params.size ?? 100,
                priority: params.priority || undefined,
                search: params.search?.trim() || undefined,
                sortDir: params.sortDir ?? "desc",
            },
            timeout: 15000,
        });
        return data;
    },
};
