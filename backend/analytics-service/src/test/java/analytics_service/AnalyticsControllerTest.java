package analytics_service;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
public class AnalyticsControllerTest {
    private static final java.util.concurrent.atomic.AtomicBoolean unavailable = new java.util.concurrent.atomic.AtomicBoolean();
    private static final java.util.concurrent.atomic.AtomicReference<String> forwardedAuth = new java.util.concurrent.atomic.AtomicReference<>();
    private static final com.sun.net.httpserver.HttpServer downstream;
    static {
        try {
            downstream = com.sun.net.httpserver.HttpServer.create(new java.net.InetSocketAddress("127.0.0.1", 0), 0);
            downstream.createContext("/", exchange -> {
                forwardedAuth.set(exchange.getRequestHeaders().getFirst("Authorization"));
                byte[] body = (unavailable.get() ? "Unavailable" : "{\"content\":[],\"totalPages\":1}").getBytes(java.nio.charset.StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set("Content-Type", "application/json");
                exchange.sendResponseHeaders(unavailable.get() ? 503 : 200, body.length);
                try (var output = exchange.getResponseBody()) { output.write(body); }
            });
            downstream.start();
        } catch (java.io.IOException e) { throw new ExceptionInInitializerError(e); }
    }
    @org.springframework.test.context.DynamicPropertySource
    static void services(org.springframework.test.context.DynamicPropertyRegistry registry) {
        for (String domain : java.util.List.of("lead", "customer", "sales", "support")) {
            registry.add("services." + domain + ".url", () -> "http://127.0.0.1:" + downstream.getAddress().getPort());
        }
    }
    @org.junit.jupiter.api.AfterAll
    static void stopDownstream() { downstream.stop(0); }


    @Autowired
    private WebApplicationContext webApplicationContext;

    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        unavailable.set(false);
        this.mockMvc = MockMvcBuilders.webAppContextSetup(webApplicationContext).build();
    }

    @Test
    void unavailableServiceIsAnErrorRatherThanAnEmptyDashboard() throws Exception {
        unavailable.set(true);
        mockMvc.perform(get("/api/v1/analytics/dashboard-stats")).andExpect(status().isBadGateway());
    }

    @Test
    void bearerIsForwardedAndEmptyCompanyHasZeroRevenue() throws Exception {
        mockMvc.perform(get("/api/v1/analytics/dashboard-stats").header("Authorization", "Bearer test-user-token"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.totalRevenue").value(0))
                .andExpect(jsonPath("$.totalLeads").value(0));
        org.junit.jupiter.api.Assertions.assertEquals("Bearer test-user-token", forwardedAuth.get());
    }

    @Test
    void testDashboardStats() throws Exception {
        mockMvc.perform(get("/api/v1/analytics/dashboard-stats?range=30d"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalRevenue").isNumber())
                .andExpect(jsonPath("$.totalDeals").isNumber());
    }

    @Test
    void testRevenueAndGrowth() throws Exception {
        mockMvc.perform(get("/api/v1/analytics/revenue?range=1y"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());

        mockMvc.perform(get("/api/v1/analytics/customer-growth?range=1y"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());
    }

    @Test
    void testConversionFunnelAndPerformance() throws Exception {
        mockMvc.perform(get("/api/v1/analytics/conversion-funnel"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());

        mockMvc.perform(get("/api/v1/analytics/sales-performance"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());
    }

    @Test
    void testLeadSourcesAndDealStages() throws Exception {
        mockMvc.perform(get("/api/v1/analytics/lead-sources"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());

        mockMvc.perform(get("/api/v1/analytics/deal-stages"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());
    }

    @Test
    void testTopCustomersAndActivities() throws Exception {
        mockMvc.perform(get("/api/v1/analytics/top-customers"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());

        mockMvc.perform(get("/api/v1/analytics/recent-activities"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());

        mockMvc.perform(get("/api/v1/analytics/ticket-status"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.statuses").isArray());
    }
}
