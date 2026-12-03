import { expect, test } from "@playwright/test";

const gateway = "http://localhost:8080";
const user = { id: 42, username: "tester", email: "tester@example.com", role: "SALES", status: "ACTIVE" };
const conversations = [1, 2].map((id) => ({
    id, type: "GROUP", name: id === 1 ? "Team Alpha" : "Team Beta", avatarUrl: null,
    creatorId: 42, lastMessageId: null, lastMessageAt: null, lastMessage: null,
    unreadCount: 0, myRole: "OWNER", participants: [],
    createdAt: "2026-11-29T09:00:00", updatedAt: "2026-11-29T09:00:00",
}));

test.beforeEach(async ({ page }) => {
    await page.addInitScript((profile) => localStorage.setItem("crm-soa.auth.backend.v1", JSON.stringify({ token: "test-chat-token", user: profile })), user);
    await page.route("http://localhost:8081/**", (route) => {
        if (route.request().url().endsWith("/auth/me")) return route.fulfill({ json: user });
        return route.fulfill({ json: {} });
    });
    await page.route(`${gateway}/**`, (route) => {
        const path = new URL(route.request().url()).pathname;
        if (path.endsWith("/chat/conversations")) return route.fulfill({ json: conversations });
        if (path.endsWith("/chat/unread-summary")) return route.fulfill({ json: { totalUnreadCount: 0, conversationUnreadMap: {} } });
        if (path.endsWith("/chat/presence")) return route.fulfill({ json: { onlineUserIds: [], lastSeenByUserId: {} } });
        if (path.endsWith("/messages")) return route.fulfill({ json: { items: [], nextCursor: null, hasMore: false } });
        if (path.endsWith("/chat/users")) return route.fulfill({ json: [] });
        if (path.endsWith("/notifications")) return route.fulfill({ json: [] });
        if (path.endsWith("/unread-count")) return route.fulfill({ json: 0 });
        if (path.endsWith("/ws-ticket")) return route.fulfill({ status: 503, json: { message: "No websocket in isolated tests" } });
        return route.fulfill({ json: {} });
    });
});

test("switching chat preserves each draft and clears the unsent attachment", async ({ page }) => {
    await page.goto("/chat");
    await page.getByText("Team Alpha", { exact: true }).first().click();
    const composer = page.getByPlaceholder(/Nhắn tin cho Team Alpha/);
    await composer.fill("Alpha draft");
    await page.locator('input[type="file"]').setInputFiles({ name: "alpha-only.txt", mimeType: "text/plain", buffer: Buffer.from("Alpha attachment") });
    await expect(page.getByText("alpha-only.txt", { exact: true })).toBeVisible();
    await page.getByText("Team Beta", { exact: true }).first().click();
    await expect(page.getByPlaceholder(/Nhắn tin cho Team Beta/)).toHaveValue("");
    await expect(page.getByText("alpha-only.txt", { exact: true })).toHaveCount(0);
    await page.getByPlaceholder(/Nhắn tin cho Team Beta/).fill("Beta draft");
    await page.getByText("Team Alpha", { exact: true }).first().click();
    await expect(page.getByPlaceholder(/Nhắn tin cho Team Alpha/)).toHaveValue("Alpha draft");
    await expect(page.getByText("alpha-only.txt", { exact: true })).toHaveCount(0);
});

test("reopening group creation resets unsaved fields and Escape closes it", async ({ page }) => {
    await page.goto("/chat");
    await page.getByTitle("Tạo nhóm mới", { exact: true }).click();
    const name = page.getByPlaceholder("Ví dụ: Team Kinh Doanh Miền Nam, Dự án Alpha...");
    await name.fill("Unsaved group");
    await page.keyboard.press("Escape");
    await expect(name).toHaveCount(0);
    await page.getByTitle("Tạo nhóm mới", { exact: true }).click();
    await expect(name).toHaveValue("");
    await page.keyboard.press("Escape");
    await expect(name).toHaveCount(0);
});

test("a websocket ticket arriving after logout cannot start a connection", async ({ page }) => {
    let release!: () => void;
    let requested!: () => void;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    const started = new Promise<void>((resolve) => { requested = resolve; });
    const sockets: string[] = [];
    page.on("websocket", (socket) => { if (socket.url().includes("/ws/chat")) sockets.push(socket.url()); });
    await page.route(`${gateway}/api/v1/chat/ws-ticket`, async (route) => {
        requested();
        await gate;
        await route.fulfill({ json: { ticket: "late-single-use-ticket" } });
    });
    await page.goto("/chat");
    await started;
    await page.evaluate(async () => {
        const path = "/src/stores/authStore.ts";
        const { useAuthStore } = await import(path);
        useAuthStore.getState().logout();
    });
    await expect(page).toHaveURL(/\/login$/);
    const ticketResponse = page.waitForResponse(`${gateway}/api/v1/chat/ws-ticket`);
    release();
    await ticketResponse;
    await expect(page.getByRole("button", { name: "Đăng nhập", exact: true })).toBeVisible();
    expect(sockets).toEqual([]);
    await expect(page.waitForRequest(`${gateway}/api/v1/chat/ws-ticket`, { timeout: 2200 })).rejects.toThrow();
});
