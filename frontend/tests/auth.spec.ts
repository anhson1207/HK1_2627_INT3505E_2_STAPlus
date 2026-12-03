import { expect, test, type Page } from "@playwright/test";

// Isolated UI/API-contract regressions. These tests never mutate a local CRM database.
const storageKey = "crm-soa.auth.backend.v1";
const authOrigin = "http://localhost:8081";
const gateway = "http://localhost:8080";
const credentials = { username: "sales@example.com", password: "Test@123456" };
const profile = { id: 42, username: "sales", email: credentials.username, role: "SALES", status: "ACTIVE" };

async function reply(page: Page, path: string, body: unknown, status = 200) {
    await page.route(path, (route) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) }));
}
async function login(page: Page) {
    await page.goto("/login");
    await page.getByLabel("Tên đăng nhập hoặc Email", { exact: true }).fill(credentials.username);
    await page.getByLabel("Mật khẩu", { exact: true }).fill(credentials.password);
    await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
}

test.beforeEach(async ({ page }) => {
    await page.route(`${authOrigin}/**`, (route) => route.abort());
    await page.route(`${gateway}/**`, (route) => route.fulfill({ status: 503, contentType: "application/json", body: '{"message":"Test: service unavailable"}' }));
});

test("anonymous protected route redirects and login validates empty fields", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login$/);
    await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
    await expect(page.getByText("Vui lòng nhập tên đăng nhập", { exact: true })).toBeVisible();
    await expect(page.getByText("Vui lòng nhập mật khẩu", { exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: /Quên mật khẩu/ })).toBeVisible();
});

test("registration offers company setup and employee invitation flows", async ({ page }) => {
    await page.goto("/register");
    await page.getByRole("button", { name: "Tạo CRM cho doanh nghiệp", exact: true }).click();
    await expect(page).toHaveURL(/\/register\/company$/);
    await expect(page.getByPlaceholder("Ví dụ: Công ty Cổ phần Công nghệ STAPlus CRM")).toBeVisible();
    await page.goto("/register/employee");
    await expect(page.getByRole("button", { name: "Kiểm tra mã", exact: true })).toBeDisabled();
});

test("legacy invitation link preserves code and validates the current endpoint", async ({ page }) => {
    await reply(page, `${authOrigin}/api/v1/invitations/validate**`, { valid: true, companyName: "Test Company" });
    await page.goto("/join?code=TEST-CODE");
    await expect(page).toHaveURL(/\/register\/employee\?code=TEST-CODE$/);
    await expect(page.getByText("Test Company", { exact: true })).toBeVisible();
});

for (const role of ["ADMIN", "SALES", "SUPPORT", "MANAGER"]) {
    test(`${role}: login DTO, reload, role guard and logout`, async ({ page }) => {
        let calls = 0;
        await page.route(`${authOrigin}/api/v1/auth/login`, (route) => {
            calls++;
            expect(route.request().postDataJSON()).toEqual({ email: credentials.username, password: credentials.password });
            expect(route.request().headers().authorization).toBeUndefined();
            return route.fulfill({ contentType: "application/json", body: JSON.stringify({ ...profile, role, userId: profile.id, accessToken: "test-access-token" }) });
        });
        await reply(page, `${authOrigin}/api/v1/auth/me`, { ...profile, role });
        await login(page);
        await expect(page).toHaveURL(/\/dashboard$/);
        await page.reload();
        await expect(page).toHaveURL(/\/dashboard$/);
        expect(await page.evaluate((key) => JSON.parse(localStorage.getItem(key)!).user.role, storageKey)).toBe(role);
        if (role === "SALES" || role === "SUPPORT") {
            await page.goto("/analytics");
            await expect(page).toHaveURL(/\/dashboard$/);
        }
        await page.evaluate(async () => {
            const modulePath = "/src/stores/authStore.ts";
            const { useAuthStore } = await import(modulePath);
            useAuthStore.getState().logout();
        });
        await expect(page).toHaveURL(/\/login$/);
        expect(await page.evaluate((key) => localStorage.getItem(key), storageKey)).toBeNull();
        expect(calls).toBe(1);
    });
}

for (const status of [401, 403, 500]) {
    test(`login failure ${status} leaves no authenticated session`, async ({ page }) => {
        await reply(page, `${authOrigin}/api/v1/auth/login`, { message: "Không thể đăng nhập thử nghiệm" }, status);
        await login(page);
        await expect(page.getByRole("alert")).toContainText("Không thể đăng nhập thử nghiệm");
        await expect(page).toHaveURL(/\/login$/);
        expect(await page.evaluate((key) => localStorage.getItem(key), storageKey)).toBeNull();
    });
}

test("wrong password shows clear Vietnamese error message", async ({ page }) => {
    await reply(page, `${authOrigin}/api/v1/auth/login`, { detail: "Invalid credentials" }, 401);
    await login(page);
    await expect(page.getByRole("alert")).toContainText("Mật khẩu không đúng");
    await expect(page).toHaveURL(/\/login$/);
});

test("unknown account shows account not found message", async ({ page }) => {
    await reply(page, `${authOrigin}/api/v1/auth/login`, { detail: "User not found" }, 404);
    await login(page);
    await expect(page.getByRole("alert")).toContainText("Tài khoản không tồn tại");
    await expect(page).toHaveURL(/\/login$/);
});

test("offline login cannot use demo credentials or local passwords", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("crm-soa.mock-auth-users", JSON.stringify([
        { username: "admin", email: "admin@crm.local", password: "Admin@123456", role: "ADMIN", status: "ACTIVE" },
    ])));
    await page.goto("/login");
    const rejected = await page.evaluate(async () => {
        const path = "/src/services/authService.ts";
        const { authService } = await import(path);
        try { await authService.login({ username: "admin", password: "Admin@123456" }); return false; }
        catch { return true; }
    });
    expect(rejected).toBe(true);
    expect(await page.evaluate((key) => localStorage.getItem(key), storageKey)).toBeNull();
});

test("malformed successful login response cannot create a session", async ({ page }) => {
    await reply(page, `${authOrigin}/api/v1/auth/login`, { username: "sales", role: "SALES" });
    await login(page);
    await expect(page.getByRole("alert")).toContainText("Phản hồi đăng nhập từ máy chủ không hợp lệ");
    expect(await page.evaluate((key) => localStorage.getItem(key), storageKey)).toBeNull();
});

test("login submit is deduplicated while the response is pending", async ({ page }) => {
    let release!: () => void;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    let calls = 0;
    await page.route(`${authOrigin}/api/v1/auth/login`, async (route) => {
        calls++;
        await gate;
        await route.fulfill({ status: 401, contentType: "application/json", body: '{"message":"Denied"}' });
    });
    await login(page);
    await expect.poll(() => calls).toBe(1);
    await page.locator("form").dispatchEvent("submit");
    release();
    await expect(page.getByRole("alert")).toContainText("Denied");
    expect(calls).toBe(1);
});

for (const action of ["forgotPassword", "resetPassword", "register"]) {
    test(`offline ${action} fails without writing mock data`, async ({ page }) => {
        await page.goto("/login");
        const result = await page.evaluate(async (method) => {
            const path = "/src/services/authService.ts";
            const { authService } = await import(path);
            try {
                if (method === "forgotPassword") await authService.forgotPassword({ email: "admin@crm.local" });
                else if (method === "resetPassword") await authService.resetPassword({ email: "admin@crm.local", token: "demo-token-123", newPassword: "New@123456" });
                else await authService.register({ username: "newuser", email: "new@example.com", password: "New@123456" });
                return false;
            } catch { return true; }
        }, action);
        expect(result).toBe(true);
        expect(await page.evaluate(() => Object.keys(localStorage).some((key) => key.includes("mock-auth") || key.includes("reset-token")))).toBe(false);
    });
}

for (const service of ["leads", "notifications", "analytics", "reminders"]) {
    test(`${service}: API failure is reported instead of returning demo data`, async ({ page }) => {
        await page.goto("/login");
        const rejected = await page.evaluate(async (name) => {
            try {
                if (name === "leads") { const path = "/src/services/leadService.ts"; const { leadService } = await import(path); await leadService.getLeads(); }
                if (name === "notifications") { const path = "/src/services/notificationService.ts"; const { notificationService } = await import(path); await notificationService.getNotifications(); }
                if (name === "analytics") { const path = "/src/services/analyticsService.ts"; const { analyticsService } = await import(path); await analyticsService.getDashboardStats("30d"); }
                if (name === "reminders") { const path = "/src/services/reminderService.ts"; const { reminderService } = await import(path); await reminderService.getReminders(); }
                return false;
            } catch { return true; }
        }, service);
        expect(rejected).toBe(true);
    });
}

test("mobile registration and login fit the viewport", async ({ page }, testInfo) => {
    await page.setViewportSize({ width: 390, height: 844 });
    for (const path of ["/register", "/login", "/register/employee", "/register/company"]) {
        await page.goto(path);
        await expect(page.locator("h1:visible, h2:visible").first()).toBeVisible();
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
        await page.screenshot({ path: testInfo.outputPath(`${path.replaceAll("/", "-")}-mobile.png`), fullPage: true });
    }
});

test("pending employee with null role/profile reaches approval status", async ({ page }) => {
    await reply(page, `${authOrigin}/api/v1/auth/login`, {
        userId: 43, username: "pending", role: null, status: "PENDING", fullName: null,
        accessToken: "pending-access-token", isOwner: false,
    });
    // An unavailable profile endpoint must preserve the validated pending login response.
    await login(page);
    await expect(page).toHaveURL(/\/pending-approval$/);
    expect(await page.evaluate((key) => JSON.parse(localStorage.getItem(key)!).user.role, storageKey)).toBe("UNASSIGNED");
});

test("legacy demo session is not restored", async ({ page }) => {
    await page.addInitScript(({ key, user }) => localStorage.setItem(key, JSON.stringify({
        token: "demo-admin-token", user,
    })), { key: storageKey, user: profile });
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login$/);
});

for (const keepNewSession of [false, true]) {
    test(`late 401 ${keepNewSession ? "preserves a newer session" : "clears the matching session"}`, async ({ page }) => {
        await page.addInitScript(({ key, user }) => localStorage.setItem(key, JSON.stringify({ token: "original-token", user })), { key: storageKey, user: profile });
        await page.goto("/dashboard");
        await expect(page).toHaveURL(/\/dashboard$/);
        let release!: () => void;
        let requested!: () => void;
        const gate = new Promise<void>((resolve) => { release = resolve; });
        const sent = new Promise<void>((resolve) => { requested = resolve; });
        await page.route(`${gateway}/api/v1/leads/999999`, async (route) => {
            expect(route.request().headers().authorization).toBe("Bearer original-token");
            requested();
            await gate;
            await route.fulfill({ status: 401, contentType: "application/json", body: '{"message":"Expired"}' });
        });
        const pending = page.evaluate(async () => {
            const path = "/src/services/api.ts";
            const { default: api } = await import(path);
            await api.get("/leads/999999").catch(() => undefined);
        });
        await sent;
        if (keepNewSession) await page.evaluate(async () => {
            const path = "/src/stores/authStore.ts";
            const { useAuthStore } = await import(path);
            useAuthStore.setState({ token: "new-token" });
        });
        release();
        await pending;
        await expect(page).toHaveURL(keepNewSession ? /\/dashboard$/ : /\/login$/);
    });
}
