import { isAxiosError } from "axios";
import api from "./api";
import type { Notification, NotificationType } from "../types/notification";

export const NOTIFICATIONS_CHANGED_EVENT = "crm-soa:notifications-changed";

export interface BackendNotification {
    id: number;
    userId?: number;
    type: NotificationType;
    title: string;
    message: string;
    targetUrl?: string | null;
    isRead?: boolean;
    read?: boolean;
    createdAt: string;
}

function normalizeNotificationTargetUrl(rawUrl?: string | null): string | undefined {
    if (!rawUrl || !rawUrl.trim()) return undefined;
    const trimmed = rawUrl.trim();
    const discountMatch = trimmed.match(/^\/deals\/(\d+)\/discount-requests(?:\/\d+)?$/);
    if (discountMatch) {
        return `/deals/${discountMatch[1]}#discount-approval`;
    }
    return trimmed;
}

export function mapNotificationFromApi(data: BackendNotification): Notification {
    return {
        id: data.id,
        type: data.type,
        title: data.title,
        message: data.message,
        targetUrl: normalizeNotificationTargetUrl(data.targetUrl),
        read: Boolean(data.read ?? data.isRead),
        createdAt: data.createdAt,
    };
}

// Cache successful server responses and transient chat notifications only.
let localCache: Notification[] = [];

function notifyChange() {
    if (typeof window !== "undefined") {
        window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED_EVENT));
    }
}

export const notificationService = {
    getNotifications: async (): Promise<Notification[]> => {
        const { data } = await api.get<BackendNotification[]>("/notifications");
        if (!Array.isArray(data)) throw new Error("Phản hồi thông báo từ máy chủ không hợp lệ.");
        localCache = data.map(mapNotificationFromApi);
        return [...localCache].sort((a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt));
    },
    getUnreadCount: async (): Promise<number> => {
        const { data } = await api.get<number | { count: number }>("/notifications/unread-count");
        const count = typeof data === "number" ? data : data?.count;
        if (typeof count !== "number") throw new Error("Phản hồi số thông báo từ máy chủ không hợp lệ.");
        return count;
    },
    markAsRead: async (id: number): Promise<void> => {
        await api.patch(`/notifications/${id}/read`);
        localCache = localCache.map((item) => item.id === id ? { ...item, read: true } : item);
        notifyChange();
    },
    markAllAsRead: async (): Promise<void> => {
        await api.patch("/notifications/read-all");
        localCache = localCache.map((item) => ({ ...item, read: true }));
        notifyChange();
    },
    // DELETE /api/v1/notifications/{id}
    deleteNotification: async (id: number): Promise<void> => {
        try {
            await api.delete(`/notifications/${id}`);
        } catch (error) {
            if (!isAxiosError(error) || error.response?.status !== 404) {
                throw error;
            }
        }
        localCache = localCache.filter((candidate) => candidate.id !== id);
        notifyChange();
    },

    // Local / Chat store notifications
    addNotification: (item: Omit<Notification, "id" | "createdAt" | "read">): Notification => {
        const newItem: Notification = {
            id: Date.now(),
            ...item,
            read: false,
            createdAt: new Date().toISOString(),
        };
        localCache = [newItem, ...localCache];
        notifyChange();
        return newItem;
    },
};
