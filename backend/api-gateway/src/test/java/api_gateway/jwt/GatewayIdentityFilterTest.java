package api_gateway.jwt;

import io.jsonwebtoken.Jwts;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import java.util.concurrent.atomic.AtomicBoolean;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class GatewayIdentityFilterTest {
    @Test
    void anonymousClientCannotSpoofIdentityToReachDeals() throws Exception {
        var filter = new GatewayIdentityFilter(mock(GatewayJwtService.class));
        var request = new MockHttpServletRequest("GET", "/deals");
        request.addHeader("X-User-Role", "ADMIN");
        var response = new MockHttpServletResponse();
        var called = new AtomicBoolean();
        filter.doFilter(request, response, (req, res) -> called.set(true));
        assertEquals(401, response.getStatus());
        assertFalse(called.get());
    }

    @Test
    void publicLoginStripsSpoofedIdentity() throws Exception {
        var filter = new GatewayIdentityFilter(mock(GatewayJwtService.class));
        var request = new MockHttpServletRequest("POST", "/api/v1/auth/login");
        request.addHeader("X-User-Id", "999");
        filter.doFilter(request, new MockHttpServletResponse(), (req, res) ->
                assertNull(((HttpServletRequest) req).getHeader("X-User-Id")));
    }

    @Test
    void salesCannotReachCompanyAnalytics() throws Exception {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("valid")).thenReturn(Jwts.claims().subject("sales@example.com")
                .add("userId", 1).add("role", "SALES").add("status", "ACTIVE").build());
        var request = new MockHttpServletRequest("GET", "/api/v1/analytics/dashboard-stats");
        request.addHeader("Authorization", "Bearer valid");
        var response = new MockHttpServletResponse();
        new GatewayIdentityFilter(jwt).doFilter(request, response, (req, res) -> fail("Must not forward"));
        assertEquals(403, response.getStatus());
    }

    @Test
    void pendingUserCannotReachBusinessData() throws Exception {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("pending")).thenReturn(Jwts.claims().subject("pending@example.com")
                .add("userId", 1).add("role", "SALES").add("status", "PENDING").build());
        var request = new MockHttpServletRequest("GET", "/deals");
        request.addHeader("Authorization", "Bearer pending");
        var response = new MockHttpServletResponse();
        new GatewayIdentityFilter(jwt).doFilter(request, response, (req, res) -> fail("Must not forward"));
        assertEquals(403, response.getStatus());
    }
    @Test
    void activeIdentityComesFromTheTokenAndNotClientHeaders() throws Exception {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("active")).thenReturn(Jwts.claims().subject("sales@example.com")
                .add("userId", 42).add("role", "SALES").add("status", "ACTIVE").build());
        var request = new MockHttpServletRequest("GET", "/deals");
        request.addHeader("Authorization", "Bearer active");
        request.addHeader("X-User-Role", "ADMIN");
        request.addHeader("X-User-Id", "999");
        var forwarded = new AtomicBoolean();
        new GatewayIdentityFilter(jwt).doFilter(request, new MockHttpServletResponse(), (req, res) -> {
            forwarded.set(true);
            var authenticated = (HttpServletRequest) req;
            assertEquals("SALES", authenticated.getHeader("X-User-Role"));
            assertEquals("42", authenticated.getHeader("X-User-Id"));
        });
        assertTrue(forwarded.get());
    }

    @Test
    void pendingEmployeeCanCheckApprovalStatus() throws Exception {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("pending")).thenReturn(Jwts.claims().subject("pending@example.com")
                .add("userId", 42).add("role", "UNASSIGNED").add("status", "PENDING").build());
        var request = new MockHttpServletRequest("GET", "/api/v1/me/join-status");
        request.addHeader("Authorization", "Bearer pending");
        var forwarded = new AtomicBoolean();
        new GatewayIdentityFilter(jwt).doFilter(request, new MockHttpServletResponse(), (req, res) -> forwarded.set(true));
        assertTrue(forwarded.get());
    }

    @Test
    void invalidTokenCannotReachBusinessData() throws Exception {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("invalid")).thenThrow(new IllegalArgumentException("Invalid token"));
        var request = new MockHttpServletRequest("GET", "/deals");
        request.addHeader("Authorization", "Bearer invalid");
        var response = new MockHttpServletResponse();
        new GatewayIdentityFilter(jwt).doFilter(request, response, (req, res) -> fail("Must not forward"));
        assertEquals(401, response.getStatus());
    }

    @Test
    void businessValidationErrorsAreNotMisreportedAsInvalidTokens() {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("active")).thenReturn(Jwts.claims().subject("sales@example.com")
                .add("userId", 42).add("role", "SALES").add("status", "ACTIVE").build());
        var request = new MockHttpServletRequest("POST", "/deals");
        request.addHeader("Authorization", "Bearer active");
        var response = new MockHttpServletResponse();
        assertThrows(IllegalArgumentException.class, () -> new GatewayIdentityFilter(jwt).doFilter(request, response,
                (req, res) -> { throw new IllegalArgumentException("Invalid amount"); }));
        assertNotEquals(401, response.getStatus());
    }

    @Test
    void publicLeadWebhookAllowsAnonymousPostAndStripsSpoofedIdentity() throws Exception {
        var filter = new GatewayIdentityFilter(mock(GatewayJwtService.class));
        var request = new MockHttpServletRequest("POST", "/api/v1/leads/webhook/website");
        request.addHeader("X-User-Role", "ADMIN");
        request.addHeader("X-User-Id", "1");
        var response = new MockHttpServletResponse();
        var forwarded = new AtomicBoolean();
        filter.doFilter(request, response, (req, res) -> {
            forwarded.set(true);
            var clean = (HttpServletRequest) req;
            assertNull(clean.getHeader("X-User-Role"));
            assertNull(clean.getHeader("X-User-Id"));
        });
        assertTrue(forwarded.get());
        assertNotEquals(401, response.getStatus());
    }

    @Test
    void leadWebhookRejectsAnonymousGetRequests() throws Exception {
        var filter = new GatewayIdentityFilter(mock(GatewayJwtService.class));
        var request = new MockHttpServletRequest("GET", "/api/v1/leads/webhook/website");
        var response = new MockHttpServletResponse();
        var forwarded = new AtomicBoolean();
        filter.doFilter(request, response, (req, res) -> forwarded.set(true));
        assertEquals(401, response.getStatus());
        assertFalse(forwarded.get());
    }

    @Test
    void supportCannotAccessAiScoringEndpoints() throws Exception {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("support")).thenReturn(Jwts.claims().subject("support01@crm.example")
                .add("userId", 12).add("role", "SUPPORT").add("status", "ACTIVE").build());
        var request = new MockHttpServletRequest("GET", "/api/v1/ai/leads/ranking");
        request.addHeader("Authorization", "Bearer support");
        var response = new MockHttpServletResponse();
        new GatewayIdentityFilter(jwt).doFilter(request, response, (req, res) -> fail("Must not forward"));
        assertEquals(403, response.getStatus());
    }

    @Test
    void salesCanAccessAiLeadScoringButNotModelMetrics() throws Exception {
        var jwt = mock(GatewayJwtService.class);
        when(jwt.validateAndExtractClaims("sales")).thenReturn(Jwts.claims().subject("sales01@crm.example")
                .add("userId", 2).add("role", "SALES").add("status", "ACTIVE").build());

        var reqLead = new MockHttpServletRequest("POST", "/api/v1/ai/leads/10/predict");
        reqLead.addHeader("Authorization", "Bearer sales");
        var forwarded = new AtomicBoolean();
        new GatewayIdentityFilter(jwt).doFilter(reqLead, new MockHttpServletResponse(), (req, res) -> forwarded.set(true));
        assertTrue(forwarded.get());

        var reqModels = new MockHttpServletRequest("GET", "/api/v1/ai/models");
        reqModels.addHeader("Authorization", "Bearer sales");
        var resModels = new MockHttpServletResponse();
        new GatewayIdentityFilter(jwt).doFilter(reqModels, resModels, (req, res) -> fail("Must not forward"));
        assertEquals(403, resModels.getStatus());
    }

}
