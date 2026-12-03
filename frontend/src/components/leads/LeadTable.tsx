import { ArrowUpDown, Eye, MoreHorizontal, Pencil, Trash2, UserCheck, UserRoundSearch } from "lucide-react";
import { IconButton, Menu, MenuItem } from "@mui/material";
import { useState, type MouseEvent } from "react";

import type { LeadAiRankingItem } from "../../types/ai";
import type { Lead } from "../../types/lead";
import { LeadPriorityBadge } from "../ai/PriorityBadge";
import LeadSourceBadge from "./LeadSourceBadge";
import StatusChip from "../common/StatusChip";

interface LeadTableProps {
    leads: Lead[];
    aiScores?: Record<number, LeadAiRankingItem>;
    sortByAi?: "none" | "desc" | "asc";
    onToggleSortByAi?: () => void;
    onView: (lead: Lead) => void;
    onEdit: (lead: Lead) => void;
    onDelete: (lead: Lead) => void;
    onConvert?: (lead: Lead) => void;
}

export default function LeadTable({
    leads,
    aiScores,
    sortByAi = "none",
    onToggleSortByAi,
    onView,
    onEdit,
    onDelete,
    onConvert,
}: LeadTableProps) {
    const [menu, setMenu] = useState<{ anchor: HTMLElement; lead: Lead } | null>(null);

    const openMenu = (event: MouseEvent<HTMLElement>, lead: Lead) => {
        event.stopPropagation();
        setMenu({ anchor: event.currentTarget, lead });
    };

    const runAction = (action: (lead: Lead) => void) => {
        if (menu) action(menu.lead);
        setMenu(null);
    };

    if (leads.length === 0) {
        return (
            <div className="flex min-h-72 flex-col items-center justify-center px-6 text-center">
                <div className="mb-3 rounded-full bg-(--crm-surface-hover) p-4 text-(--crm-text-muted)">
                    <UserRoundSearch size={28} />
                </div>
                <p className="font-medium text-(--crm-text)">Không tìm thấy Lead</p>
                <p className="crm-page-description">Thử thay đổi từ khóa hoặc bộ lọc hiện tại.</p>
            </div>
        );
    }

    return (
        <>
            <div className="crm-table-wrap">
                <table className="crm-table">
                    <thead>
                        <tr className="border-b border-(--crm-border) bg-(--crm-surface-subtle)">
                            <th style={{ width: "18%" }} className="px-4 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Tên Lead</th>
                            <th style={{ width: "17%" }} className="px-4 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Email</th>
                            <th style={{ width: "11%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Số điện thoại</th>
                            <th style={{ width: "11%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Nguồn</th>
                            <th style={{ width: "11%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Trạng thái</th>
                            <th style={{ width: "13%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">
                                {onToggleSortByAi ? (
                                    <button
                                        type="button"
                                        onClick={onToggleSortByAi}
                                        title="Sắp xếp theo điểm tiềm năng AI (dự đoán chuyển đổi 30 ngày)"
                                        className={`inline-flex items-center gap-1 hover:text-(--crm-primary) ${sortByAi !== "none" ? "text-(--crm-primary)" : ""}`}
                                    >
                                        <span>AI Score</span>
                                        <ArrowUpDown size={13} />
                                    </button>
                                ) : (
                                    "AI Score"
                                )}
                            </th>
                            <th style={{ width: "13%" }} className="px-3 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Phụ trách</th>
                            <th style={{ width: "6%" }} className="px-2 py-3.5 text-center text-xs font-semibold text-(--crm-text-secondary)">Thao tác</th>
                        </tr>
                    </thead>
                    <tbody>
                        {leads.map((lead) => {
                            const ai = aiScores?.[lead.id];
                            return (
                            <tr
                                key={lead.id}
                                className="cursor-pointer border-b border-(--crm-border-subtle) transition last:border-b-0 hover:bg-(--crm-surface-subtle)"
                                onClick={() => onView(lead)}
                            >
                                <td className="px-4 py-4 text-center">
                                    <p className="truncate text-center text-sm font-semibold text-(--crm-heading)" title={`${lead.firstName} ${lead.lastName}`}>{lead.firstName} {lead.lastName}</p>
                                    <p className="mt-1.5 truncate text-center text-xs text-(--crm-text-muted)" title={lead.company || "Chưa có công ty"}>{lead.company || "Chưa có công ty"}</p>
                                </td>
                                <td className="px-4 py-4 text-center text-sm text-(--crm-text-secondary)">
                                    <span className="block truncate text-center" title={lead.email}>{lead.email}</span>
                                </td>
                                <td className="whitespace-nowrap px-3 py-4 text-center text-sm text-(--crm-text-secondary)">{lead.phone}</td>
                                <td className="whitespace-nowrap px-2 py-4 text-center text-sm text-(--crm-text-secondary)">
                                    <LeadSourceBadge source={lead.source} />
                                </td>
                                <td className="whitespace-nowrap px-3 py-4 text-center"><StatusChip status={lead.status} /></td>
                                <td className="whitespace-nowrap px-3 py-4 text-center">
                                    {ai && lead.status !== "CONVERTED" && lead.status !== "LOST" ? (
                                        <div
                                            className="inline-flex w-[116px] items-center gap-2"
                                            title={`Xác suất chuyển đổi 30 ngày: ${(ai.conversionProbability * 100).toFixed(1)}% · Cập nhật: ${new Date(ai.predictedAt).toLocaleString("vi-VN")}`}
                                        >
                                            <span className="w-6 shrink-0 text-right text-sm font-bold tabular-nums text-(--crm-heading)">{ai.score}</span>
                                            <LeadPriorityBadge priority={ai.priority} />
                                        </div>
                                    ) : (
                                        <span className="inline-block w-[116px] text-center text-xs text-(--crm-text-muted)">—</span>
                                    )}
                                </td>
                                <td className="px-3 py-4 text-center">
                                    {lead.ownerName ? (
                                        <div className="inline-flex w-[140px] items-center gap-2 text-left overflow-hidden">
                                            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-(--crm-info-soft) text-xs font-semibold text-(--crm-primary)">
                                                {lead.ownerName.trim().charAt(0).toLocaleUpperCase("vi")}
                                            </div>
                                            <span className="truncate text-sm text-(--crm-text-secondary)" title={lead.ownerName}>{lead.ownerName}</span>
                                        </div>
                                    ) : <span className="inline-block w-[140px] text-center text-sm text-(--crm-text-muted)">Chưa phân công</span>}
                                </td>
                                <td className="px-2 py-4 text-center">
                                    <IconButton size="small" aria-label={`Thao tác với ${lead.firstName} ${lead.lastName}`} onClick={(event) => openMenu(event, lead)}>
                                        <MoreHorizontal size={18} />
                                    </IconButton>
                                </td>
                            </tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>

            <Menu anchorEl={menu?.anchor} open={Boolean(menu)} onClose={() => setMenu(null)}>
                <MenuItem onClick={() => runAction(onView)}><Eye size={16} className="mr-2" /> Xem chi tiết</MenuItem>
                <MenuItem onClick={() => runAction(onEdit)}><Pencil size={16} className="mr-2" /> Chỉnh sửa</MenuItem>
                {menu?.lead.status !== "CONVERTED" && onConvert && (
                    <MenuItem onClick={() => runAction(onConvert)} sx={{ color: "teal", fontWeight: 600 }}>
                        <UserCheck size={16} className="mr-2" /> Chuyển đổi thành Khách hàng
                    </MenuItem>
                )}
                <MenuItem onClick={() => runAction(onDelete)} sx={{ color: "error.main" }}>
                    <Trash2 size={16} className="mr-2" /> Xóa
                </MenuItem>
            </Menu>
        </>
    );
}
