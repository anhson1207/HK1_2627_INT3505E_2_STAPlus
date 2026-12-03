import api from "./api";
import type {
    AnalyticsRange,
    ConversionFunnelItem,
    CustomerGrowthStat,
    DashboardStats,
    DealStageStat,
    LeadSourceStat,
    MonthlyRevenue,
    RecentActivity,
    SalesPerformanceStat,
    TicketOverviewData,
    TopCustomer,
} from "../types/analytics";

export const analyticsService = {
    getDashboardStats: async (range: AnalyticsRange): Promise<DashboardStats> => {
        const response = await api.get<DashboardStats>(`/analytics/dashboard-stats?range=${range}`);
        return response.data;
    },
    getRevenueByMonth: async (range: AnalyticsRange): Promise<MonthlyRevenue[]> => {
        const response = await api.get<MonthlyRevenue[]>(`/analytics/revenue?range=${range}`);
        return response.data;
    },
    getLeadSourceStats: async (): Promise<LeadSourceStat[]> => {
        const response = await api.get<LeadSourceStat[]>("/analytics/lead-sources");
        return response.data;
    },
    getDealStageStats: async (range: AnalyticsRange): Promise<DealStageStat[]> => {
        const response = await api.get<DealStageStat[]>(`/analytics/deal-stages?range=${range}`);
        return response.data;
    },
    getTicketStatusStats: async (): Promise<TicketOverviewData> => {
        const response = await api.get<TicketOverviewData>("/analytics/ticket-status");
        return response.data;
    },
    getTopCustomers: async (range: AnalyticsRange): Promise<TopCustomer[]> => {
        const response = await api.get<TopCustomer[]>(`/analytics/top-customers?range=${range}`);
        return response.data;
    },
    getRecentActivities: async (range: AnalyticsRange): Promise<RecentActivity[]> => {
        const response = await api.get<RecentActivity[]>(`/analytics/recent-activities?range=${range}`);
        return response.data;
    },
    getSalesPerformance: async (range: AnalyticsRange): Promise<SalesPerformanceStat[]> => {
        const response = await api.get<SalesPerformanceStat[]>(`/analytics/sales-performance?range=${range}`);
        return response.data;
    },
    getCustomerGrowth: async (range: AnalyticsRange): Promise<CustomerGrowthStat[]> => {
        const response = await api.get<CustomerGrowthStat[]>(`/analytics/customer-growth?range=${range}`);
        return response.data;
    },
    getConversionFunnel: async (): Promise<ConversionFunnelItem[]> => {
        const response = await api.get<ConversionFunnelItem[]>("/analytics/conversion-funnel");
        return response.data;
    },
};

export function getAnalyticsErrorMessage(error: unknown) {
    return error instanceof Error ? error.message : "Không thể tải dữ liệu dashboard";
}
