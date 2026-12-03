import api, { ApiError } from "./api";
import { mockLeads } from "../data/mockLeads";
import type { AssignmentRule, AutoAssignResult, ConvertLeadPayload, ConvertLeadResult, Lead, LeadPayload, LeadQuery, LeadSource, LeadStatus } from "../types/lead";
import { customerService } from "./customerService";
import { dealService } from "./dealService";
import { userService } from "./userService";
import { chatService } from "./chatService";
import { useAuthStore } from "../stores/authStore";

export interface SalesRepresentativeOption {
    id: number;
    name: string;
    email: string;
    role: string;
    department?: string;
    avatarColor: string;
}

const AVATAR_COLORS = [
    "bg-emerald-100 text-emerald-700",
    "bg-purple-100 text-purple-700",
    "bg-sky-100 text-sky-700",
    "bg-amber-100 text-amber-700",
    "bg-indigo-100 text-indigo-700",
    "bg-rose-100 text-rose-700",
    "bg-teal-100 text-teal-700",
    "bg-blue-100 text-blue-700",
    "bg-orange-100 text-orange-700",
    "bg-cyan-100 text-cyan-700",
];

function getAvatarColor(id: number): string {
    return AVATAR_COLORS[Math.abs(id) % AVATAR_COLORS.length];
}

const DIRECTORY_TTL_MS = 60_000;
const userDirectoryCache = new Map<number, SalesRepresentativeOption>();
let directoryLoadedAt = 0;
let directoryLoadPromise: Promise<void> | null = null;

function seedCurrentUserIntoDirectory() {
    const currentUser = useAuthStore.getState().user;
    if (!currentUser?.id) return;
    if (!userDirectoryCache.has(currentUser.id)) {
        const email = currentUser.email ?? "";
        userDirectoryCache.set(currentUser.id, {
            id: currentUser.id,
            name: currentUser.fullName?.trim() || email || `User #${currentUser.id}`,
            email,
            role: currentUser.role,
            department: currentUser.department,
            avatarColor: getAvatarColor(currentUser.id),
        });
    }
}

export async function ensureSalesDirectoryLoaded(force = false): Promise<void> {
    seedCurrentUserIntoDirectory();
    if (!force && directoryLoadedAt > 0 && Date.now() - directoryLoadedAt < DIRECTORY_TTL_MS && userDirectoryCache.size > 1) {
        return;
    }
    if (directoryLoadPromise && !force) {
        return directoryLoadPromise;
    }

    const loadTask = (async () => {
        const currentUser = useAuthStore.getState().user;
        try {
            if (currentUser?.role === "ADMIN") {
                const users = await userService.getUsers();
                userDirectoryCache.clear();
                users
                    .filter((u) => u.status === "ACTIVE")
                    .forEach((u) => {
                        userDirectoryCache.set(u.id, {
                            id: u.id,
                            name: u.fullName || u.email,
                            email: u.email,
                            role: u.role,
                            department: u.department ?? undefined,
                            avatarColor: getAvatarColor(u.id),
                        });
                    });
                directoryLoadedAt = Date.now();
                return;
            }

            const colleagues = await chatService.searchUsers("");
            colleagues.forEach((u) => {
                const email = u.email ?? "";
                userDirectoryCache.set(u.id, {
                    id: u.id,
                    name: u.fullName?.trim() || u.username || email || `User #${u.id}`,
                    email,
                    role: u.role,
                    department: u.department ?? undefined,
                    avatarColor: getAvatarColor(u.id),
                });
            });
            seedCurrentUserIntoDirectory();
            directoryLoadedAt = Date.now();
        } catch {
            seedCurrentUserIntoDirectory();
        }
    })().finally(() => {
        directoryLoadPromise = null;
    });

    directoryLoadPromise = loadTask;
    return loadTask;
}

export function getSalesOwnerName(userId?: number | null): string | undefined {
    if (!userId) return undefined;
    const cached = userDirectoryCache.get(userId);
    if (cached) return cached.name;
    const currentUser = useAuthStore.getState().user;
    if (currentUser?.id === userId) {
        return currentUser.fullName || currentUser.email;
    }
    return `Sales #${userId}`;
}

const useLeadMockApi = import.meta.env.DEV && import.meta.env.VITE_USE_LEAD_MOCK_API === "true";

export interface LeadListResponse {
    content: Lead[];
    page: number;
    size: number;
    totalElements: number;
    totalPages: number;
}

interface BackendLead {
    id: number;
    fullName: string;
    email?: string | null;
    phone?: string | null;
    company?: string | null;
    source?: string | null;
    status: LeadStatus;
    notes?: string | null;
    assignedUserId?: number | null;
    createdAt: string;
    updatedAt?: string | null;
}

interface BackendPageResponse<T> {
    content: T[];
    page: number;
    size: number;
    totalElements: number;
    totalPages: number;
    first: boolean;
    last: boolean;
}

const STORAGE_KEY = "crm-soa.leads";

function cloneSeedData(): Lead[] {
    return mockLeads.map((lead) => ({ ...lead }));
}

function readLocalLeads(): Lead[] {
    const value = localStorage.getItem(STORAGE_KEY);
    if (!value) {
        const seeds = cloneSeedData();
        localStorage.setItem(STORAGE_KEY, JSON.stringify(seeds));
        return seeds;
    }

    try {
        const leads = JSON.parse(value) as Lead[];
        return Array.isArray(leads) ? leads : cloneSeedData();
    } catch {
        const seeds = cloneSeedData();
        localStorage.setItem(STORAGE_KEY, JSON.stringify(seeds));
        return seeds;
    }
}

function writeLocalLeads(leads: Lead[]) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(leads));
}

function getLocalLeads(query: LeadQuery): LeadListResponse {
    const page = Math.max(0, query.page ?? 0);
    const size = Math.max(1, query.size ?? 10);
    const keyword = query.search?.trim().toLocaleLowerCase("vi") ?? "";

    const filtered = readLocalLeads()
        .filter((lead) => !query.status || lead.status === query.status)
        .filter((lead) => !query.source || lead.source === query.source)
        .filter((lead) => !query.assignedUserId || lead.ownerId === query.assignedUserId)
        .filter((lead) => {
            if (!keyword) return true;
            return [lead.firstName, lead.lastName, lead.email, lead.phone, lead.company, lead.ownerName]
                .filter(Boolean)
                .some((value) => value!.toLocaleLowerCase("vi").includes(keyword));
        })
        .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime());

    const totalElements = filtered.length;
    const totalPages = totalElements === 0 ? 0 : Math.ceil(totalElements / size);
    const start = page * size;

    return {
        content: filtered.slice(start, start + size),
        page,
        size,
        totalElements,
        totalPages,
    };
}

function splitFullName(fullName: string): { firstName: string; lastName: string } {
    const trimmed = (fullName || "").trim();
    if (!trimmed) return { firstName: "", lastName: "" };
    const parts = trimmed.split(/\s+/);
    if (parts.length === 1) return { firstName: parts[0], lastName: "" };
    return {
        firstName: parts[0],
        lastName: parts.slice(1).join(" "),
    };
}

function combineFullName(firstName?: string, lastName?: string): string {
    return [firstName?.trim(), lastName?.trim()].filter(Boolean).join(" ") || "Chưa đặt tên";
}

function mapFrontendSourceToBackend(source?: LeadSource | ""): string | undefined {
    if (!source) return undefined;
    return source;
}

function mapBackendSourceToFrontend(source?: string | null): LeadSource {
    if (!source) return "OTHER";
    switch (source.toUpperCase()) {
        case "WEBSITE":
            return "WEBSITE";
        case "FACEBOOK":
            return "FACEBOOK";
        case "ZALO":
            return "ZALO";
        case "GOOGLE_ADS":
            return "GOOGLE_ADS";
        case "PHONE":
            return "PHONE";
        case "REFERRAL":
            return "REFERRAL";
        case "EVENT":
            return "EVENT";
        case "SOCIAL_MEDIA":
            return "FACEBOOK";
        default:
            return "OTHER";
    }
}

function mapBackendLeadToFrontend(item: BackendLead): Lead {
    const { firstName, lastName } = splitFullName(item.fullName);
    return {
        id: item.id,
        firstName,
        lastName,
        email: item.email || "",
        phone: item.phone || "",
        company: item.company || undefined,
        source: mapBackendSourceToFrontend(item.source),
        status: item.status,
        notes: item.notes || undefined,
        ownerId: item.assignedUserId || undefined,
        ownerName: getSalesOwnerName(item.assignedUserId),
        createdAt: item.createdAt,
        updatedAt: item.updatedAt || undefined,
    };
}

function mapFrontendPayloadToBackend(data: LeadPayload) {
    let assignedUserId = data.ownerId || null;
    if (!assignedUserId && data.ownerName) {
        const normalizedTarget = data.ownerName.trim().toLowerCase();
        for (const [id, rep] of userDirectoryCache.entries()) {
            if (rep.name.trim().toLowerCase() === normalizedTarget) {
                assignedUserId = id;
                break;
            }
        }
    }
    return {
        fullName: combineFullName(data.firstName, data.lastName),
        email: data.email?.trim() || null,
        phone: data.phone?.trim() || null,
        company: data.company?.trim() || null,
        source: mapFrontendSourceToBackend(data.source) ?? "OTHER",
        status: data.status,
        notes: data.notes?.trim() || null,
        assignedUserId,
    };
}

export function getErrorMessage(error: unknown): string {
    if (error instanceof ApiError || error instanceof Error) return error.message;
    return "Đã xảy ra lỗi. Vui lòng thử lại.";
}

export const leadService = {
    getSalesRepresentatives: async (force = false): Promise<SalesRepresentativeOption[]> => {
        await ensureSalesDirectoryLoaded(force);
        const all = Array.from(userDirectoryCache.values()).sort((a, b) => a.id - b.id);
        const salesOnly = all.filter((u) => u.role === "SALES");
        if (salesOnly.length > 0) return salesOnly;
        return all.filter((u) => u.role === "ADMIN" || u.role === "MANAGER");
    },

    getLeads: async (query: LeadQuery = {}): Promise<LeadListResponse> => {
        if (useLeadMockApi) return getLocalLeads(query);

        const page = Math.max(0, query.page ?? 0);
        const size = Math.min(Math.max(1, query.size ?? 10), 100);
        const [, response] = await Promise.all([
            ensureSalesDirectoryLoaded(),
            api.get<BackendPageResponse<BackendLead>>("/leads", {
                params: {
                    page,
                    size,
                    q: query.search?.trim() || undefined,
                    status: query.status || undefined,
                    source: mapFrontendSourceToBackend(query.source),
                    assignedUserId: query.assignedUserId || undefined,
                },
            }),
        ]);
        return {
            content: response.data.content.map(mapBackendLeadToFrontend),
            page: response.data.page,
            size: response.data.size,
            totalElements: response.data.totalElements,
            totalPages: response.data.totalPages,
        };
    },

    getLeadById: async (id: number): Promise<Lead> => {
        if (useLeadMockApi) {
            const lead = readLocalLeads().find((item) => item.id === id);
            if (!lead) throw new ApiError("Không tìm thấy Lead.", 404);
            return { ...lead };
        }

        const [, response] = await Promise.all([
            ensureSalesDirectoryLoaded(),
            api.get<BackendLead>(`/leads/${id}`),
        ]);
        return mapBackendLeadToFrontend(response.data);
    },

    createLead: async (data: LeadPayload): Promise<Lead> => {
        if (useLeadMockApi) {
            const leads = readLocalLeads();
            const now = new Date().toISOString();
            const lead: Lead = {
                ...data,
                id: leads.reduce((maxId, item) => Math.max(maxId, item.id), 0) + 1,
                createdAt: now,
                updatedAt: now,
            };
            writeLocalLeads([...leads, lead]);
            return { ...lead };
        }

        await ensureSalesDirectoryLoaded();
        const response = await api.post<BackendLead>("/leads", mapFrontendPayloadToBackend(data));
        return mapBackendLeadToFrontend(response.data);
    },

    updateLead: async (id: number, data: LeadPayload): Promise<Lead> => {
        if (useLeadMockApi) {
            const leads = readLocalLeads();
            const index = leads.findIndex((item) => item.id === id);
            if (index === -1) throw new ApiError("Không tìm thấy Lead.", 404);
            const updated: Lead = { ...leads[index], ...data, id, updatedAt: new Date().toISOString() };
            leads[index] = updated;
            writeLocalLeads(leads);
            return { ...updated };
        }

        await ensureSalesDirectoryLoaded();
        const response = await api.put<BackendLead>(`/leads/${id}`, mapFrontendPayloadToBackend(data));
        return mapBackendLeadToFrontend(response.data);
    },

    deleteLead: async (id: number): Promise<void> => {
        if (useLeadMockApi) {
            const leads = readLocalLeads();
            if (!leads.some((item) => item.id === id)) throw new ApiError("Không tìm thấy Lead.", 404);
            writeLocalLeads(leads.filter((item) => item.id !== id));
            return;
        }

        await api.delete(`/leads/${id}`);
    },

    importLeads: async (items: LeadPayload[]): Promise<{ imported: number; total: number; errors?: string[] }> => {
        if (!items || items.length === 0) return { imported: 0, total: 0 };

        if (useLeadMockApi) {
            const leads = readLocalLeads();
            let currentMaxId = leads.reduce((maxId, item) => Math.max(maxId, item.id), 0);
            const now = new Date().toISOString();
            const newLeads: Lead[] = items.map((item) => {
                currentMaxId += 1;
                return {
                    ...item,
                    id: currentMaxId,
                    createdAt: now,
                    updatedAt: now,
                };
            });
            writeLocalLeads([...leads, ...newLeads]);
            return { imported: newLeads.length, total: items.length };
        }

        try {
            const payload = items.map(mapFrontendPayloadToBackend);
            const response = await api.post<{ total: number; successCount: number; failureCount: number; errors: string[] }>(
                "/leads/import",
                payload
            );
            return {
                imported: response.data.successCount,
                total: response.data.total,
                errors: response.data.errors,
            };
        } catch (error) {
            // Only older backends without a batch endpoint may use individual creates.
            if (!(error instanceof ApiError) || ![404, 405].includes(error.status)) throw error;
            // Fallback to sequential create if batch endpoint is unsupported
            let imported = 0;
            for (const item of items) {
                try {
                    await api.post<BackendLead>("/leads", mapFrontendPayloadToBackend(item));
                    imported++;
                } catch {
                    // skip failed item
                }
            }
            return { imported, total: items.length };
        }
    },

    captureWebhookLead: async (
        channel: string,
        payload: { fullName: string; email?: string; phone?: string; company?: string; notes?: string; source?: LeadSource }
    ): Promise<Lead> => {
        if (useLeadMockApi) {
            const { firstName, lastName } = splitFullName(payload.fullName);
            const channelSource = payload.source || (
                channel.toLowerCase().includes("facebook") ? "FACEBOOK" :
                channel.toLowerCase().includes("zalo") ? "ZALO" :
                channel.toLowerCase().includes("google") ? "GOOGLE_ADS" :
                channel.toLowerCase().includes("phone") ? "PHONE" : "WEBSITE"
            );
            return leadService.createLead({
                firstName,
                lastName,
                email: payload.email || "",
                phone: payload.phone || "",
                company: payload.company,
                source: channelSource,
                status: "NEW",
                ownerName: undefined,
            });
        }

        await ensureSalesDirectoryLoaded();
        const response = await api.post<BackendLead>(`/leads/webhook/${channel}`, payload);
        return mapBackendLeadToFrontend(response.data);
    },

    getAssignmentRules: async (): Promise<AssignmentRule> => {
        if (useLeadMockApi) {
            const raw = localStorage.getItem("crm-soa.assignment-rules");
            if (raw) {
                try { return JSON.parse(raw) as AssignmentRule; } catch { /* ignore */ }
            }
            const leads = readLocalLeads();
            const unassigned = leads.filter((l) => !l.ownerName).length;
            return {
                enabled: true,
                strategy: "ROUND_ROBIN",
                activeSalesIds: [2, 4, 5],
                unassignedCount: unassigned,
            };
        }

        const response = await api.get<AssignmentRule>("/leads/assignment-rules");
        return response.data;
    },

    updateAssignmentRules: async (rules: AssignmentRule): Promise<AssignmentRule> => {
        if (useLeadMockApi) {
            localStorage.setItem("crm-soa.assignment-rules", JSON.stringify(rules));
            return rules;
        }

        const response = await api.put<AssignmentRule>("/leads/assignment-rules", rules);
        return response.data;
    },

    autoAssignPendingLeads: async (): Promise<AutoAssignResult> => {
        if (useLeadMockApi) {
            const leads = readLocalLeads();
            const activeSalesIds = [2, 4, 5];
            let assignedCount = 0;
            const summary: Record<number, number> = {};
            let counter = 0;

            const updated = leads.map((lead) => {
                if (!lead.ownerName) {
                    const salesId = activeSalesIds[counter % activeSalesIds.length];
                    counter++;
                    assignedCount++;
                    summary[salesId] = (summary[salesId] || 0) + 1;
                    return {
                        ...lead,
                        ownerId: salesId,
                        ownerName: getSalesOwnerName(salesId),
                    };
                }
                return lead;
            });

            writeLocalLeads(updated);
            return {
                assignedCount,
                totalUnassignedBefore: assignedCount,
                strategyUsed: "ROUND_ROBIN",
                assignmentSummary: summary,
            };
        }

        const response = await api.post<AutoAssignResult>("/leads/auto-assign");
        return response.data;
    },

    convertLead: async (id: number, payload: ConvertLeadPayload = {}): Promise<ConvertLeadResult> => {
        if (!useLeadMockApi) {
            const response = await api.post<ConvertLeadResult>(`/leads/${id}/convert`, payload);
            return response.data;
        }

        // Local fallback execution
        const leads = readLocalLeads();
        const leadIndex = leads.findIndex((item) => item.id === id);
        if (leadIndex === -1) {
            throw new ApiError("Không tìm thấy Lead để chuyển đổi.", 404);
        }

        const lead = leads[leadIndex];
        const customerName = `${lead.firstName} ${lead.lastName}`.trim();
        const customer = await customerService.createCustomer({
            name: customerName,
            email: lead.email,
            phone: lead.phone,
            company: lead.company || "",
            status: "ACTIVE",
            address: payload.customerNotes || lead.company,
            ownerName: lead.ownerName,
        });

        let dealId: number | null = null;
        let dealName: string | null = null;

        if (payload.dealName && payload.dealName.trim()) {
            dealName = payload.dealName.trim();
            try {
                const deal = await dealService.createDeal({
                    name: dealName,
                    value: payload.dealAmount || 0,
                    stage: (payload.dealStage as import("../types/deal").DealStage) || "QUALIFIED",
                    probability: 50,
                    customerId: customer.id,
                    ownerName: lead.ownerName || "Sales Rep",
                    expectedCloseDate: new Date(Date.now() + 30 * 86400000).toISOString().split("T")[0],
                });
                dealId = deal.id;
            } catch (dealErr) {
                console.warn("Could not create deal during local conversion:", dealErr);
            }
        }

        // Update local lead status
        leads[leadIndex] = {
            ...lead,
            status: "CONVERTED",
            updatedAt: new Date().toISOString(),
        };
        writeLocalLeads(leads);

        return {
            leadId: id,
            customerId: customer.id,
            customerName: customer.name,
            dealId,
            dealName,
            message: "Chuyển đổi Lead thành Khách hàng thành công!",
        };
    },
};
