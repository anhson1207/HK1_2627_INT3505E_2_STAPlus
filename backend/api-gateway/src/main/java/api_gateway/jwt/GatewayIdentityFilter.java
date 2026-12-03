
package api_gateway.jwt;

import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

@Component
public class GatewayIdentityFilter extends OncePerRequestFilter {

    private final GatewayJwtService jwtService;

    public GatewayIdentityFilter(GatewayJwtService jwtService) {
        this.jwtService = jwtService;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws ServletException, IOException {

        // Xóa các header định danh do client tự gửi.
        HttpServletRequest cleanRequest =
                new jakarta.servlet.http.HttpServletRequestWrapper(request) {
                    @Override
                    public String getHeader(String name) {
                        if (isIdentityHeader(name)) return null;
                        return super.getHeader(name);
                    }

                    @Override
                    public java.util.Enumeration<String> getHeaders(String name) {
                        if (isIdentityHeader(name)) {
                            return java.util.Collections.emptyEnumeration();
                        }
                        return super.getHeaders(name);
                    }

                    @Override
                    public java.util.Enumeration<String> getHeaderNames() {
                        return java.util.Collections.enumeration(
                                java.util.Collections.list(super.getHeaderNames())
                                        .stream()
                                        .filter(h -> !isIdentityHeader(h))
                                        .toList()
                        );
                    }
                };

        String authorization = request.getHeader("Authorization");

        if (authorization == null ||
                !authorization.startsWith("Bearer ")) {
            if (isPublic(request)) chain.doFilter(cleanRequest, response);
            else response.sendError(401, "Authentication required");
            return;
        }

        final Claims claims;
        try {
            claims = jwtService.validateAndExtractClaims(authorization.substring(7));
        } catch (IllegalArgumentException e) {
            response.sendError(401, "Invalid or expired access token");
            return;
        }

        String email = claims.getSubject();
        String role = claims.get("role", String.class);
        Number userId = claims.get("userId", Number.class);

        if (email == null || email.isBlank()
                || role == null || role.isBlank()
                || userId == null) {
            response.sendError(401, "Invalid token claims");
            return;
        }

        String status = claims.get("status", String.class);
        if (!isPublic(request) && !isAccountEndpoint(request)
                && (!"ACTIVE".equals(status) || !java.util.Set.of("ADMIN", "MANAGER", "SALES", "SUPPORT").contains(role))) {
            response.sendError(403, "Active account required");
            return;
        }
        String path = request.getRequestURI();
        if ((path.startsWith("/api/v1/analytics") || path.startsWith("/api/v1/admin") || path.startsWith("/api/v1/ai/models"))
                && !java.util.Set.of("ADMIN", "MANAGER").contains(role)) {
            response.sendError(403, "Insufficient permissions");
            return;
        }
        if (path.startsWith("/api/v1/ai")
                && !java.util.Set.of("ADMIN", "MANAGER", "SALES").contains(role)) {
            response.sendError(403, "Insufficient permissions");
            return;
        }

        HttpServletRequest authenticatedRequest =
                new jakarta.servlet.http.HttpServletRequestWrapper(cleanRequest) {

                    @Override
                    public String getHeader(String name) {
                        if (name.equalsIgnoreCase("X-User-Id"))
                            return userId.toString();
                        if (name.equalsIgnoreCase("X-User-Role"))
                            return role;
                        if (name.equalsIgnoreCase("X-User-Email"))
                            return email;

                        return super.getHeader(name);
                    }

                    @Override
                    public java.util.Enumeration<String> getHeaders(String name) {
                        String value = getHeader(name);
                        if (isIdentityHeader(name)) {
                            return java.util.Collections.enumeration(
                                    java.util.List.of(value)
                            );
                        }
                        return super.getHeaders(name);
                    }

                    @Override
                    public java.util.Enumeration<String> getHeaderNames() {
                        java.util.List<String> names =
                                new java.util.ArrayList<>(
                                        java.util.Collections.list(super.getHeaderNames())
                                );
                        names.addAll(java.util.List.of(
                                "X-User-Id", "X-User-Role", "X-User-Email"
                        ));
                        return java.util.Collections.enumeration(names);
                    }
                };

        chain.doFilter(authenticatedRequest, response);

    }

    private boolean isPublic(HttpServletRequest request) {
        String path = request.getRequestURI();
        if ("OPTIONS".equals(request.getMethod())) return true;
        if ("GET".equals(request.getMethod())) {
            return java.util.Set.of("/health", "/api/v1/setup/status", "/api/v1/invitations/validate").contains(path);
        }
        if ("POST".equals(request.getMethod())) {
            if (path.startsWith("/api/v1/leads/webhook/") && path.length() > "/api/v1/leads/webhook/".length()) {
                return true;
            }
            return java.util.Set.of(
                    "/api/v1/setup/initialize", "/api/v1/auth/login", "/api/v1/auth/register",
                    "/api/v1/auth/register/employee", "/api/v1/auth/refresh", "/api/v1/auth/logout",
                    "/api/v1/auth/forgot-password", "/api/v1/auth/reset-password").contains(path);
        }
        return false;
    }

    private boolean isAccountEndpoint(HttpServletRequest request) {
        return java.util.Set.of("/api/v1/auth/me", "/api/v1/auth/profile", "/api/v1/auth/password",
                "/api/v1/auth/preferences", "/api/v1/me/join-status").contains(request.getRequestURI());
    }

    private boolean isIdentityHeader(String name) {
        return name.equalsIgnoreCase("X-User-Id")
                || name.equalsIgnoreCase("X-User-Role")
                || name.equalsIgnoreCase("X-User-Email");
    }
}
