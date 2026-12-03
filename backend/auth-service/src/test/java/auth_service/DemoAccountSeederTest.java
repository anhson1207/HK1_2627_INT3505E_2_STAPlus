package auth_service;

import auth_service.config.DemoAccountSeeder;
import auth_service.dto.request.LoginRequest;
import auth_service.entity.Role;
import auth_service.entity.UserStatus;
import auth_service.repository.OrganizationRepository;
import auth_service.repository.UserRepository;
import auth_service.service.AuthService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:auth_demo_test;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
        "app.demo-seed.admin-password=TestAdmin@123",
        "app.demo-seed.sales-password=TestSales@123",
        "app.demo-seed.support-password=TestSupport@123"
})
@ActiveProfiles("demo")
class DemoAccountSeederTest {

    @Autowired UserRepository userRepository;
    @Autowired OrganizationRepository organizationRepository;
    @Autowired DemoAccountSeeder demoAccountSeeder;
    @Autowired PasswordEncoder passwordEncoder;
    @Autowired AuthService authService;

    @Test
    void seedsTwentyOneActiveUsersIdempotentlyWithBcryptAndValidLogin() {
        assertEquals(21, userRepository.count());
        assertEquals(1, userRepository.countByRoleAndStatus(Role.ADMIN, UserStatus.ACTIVE));
        assertEquals(10, userRepository.countByRoleAndStatus(Role.SALES, UserStatus.ACTIVE));
        assertEquals(10, userRepository.countByRoleAndStatus(Role.SUPPORT, UserStatus.ACTIVE));

        var org = organizationRepository.findFirstByOrderByIdAsc().orElseThrow();
        assertEquals("Công ty Thương mại CRM", org.getName());
        assertTrue(org.getSetupCompleted());

        var admin = userRepository.findByEmailIgnoreCase("admin@crm.example").orElseThrow();
        assertNotEquals("TestAdmin@123", admin.getPassword());
        assertTrue(admin.getPassword().startsWith("$2"));
        assertTrue(passwordEncoder.matches("TestAdmin@123", admin.getPassword()));

        // Re-running seeder must not duplicate users or organizations
        demoAccountSeeder.run();
        assertEquals(21, userRepository.count());
        assertEquals(1, organizationRepository.count());

        // Verify login & role for all 3 primary demo roles
        var adminReq = new LoginRequest();
        adminReq.setEmail("admin@crm.example");
        adminReq.setPassword("TestAdmin@123");
        var adminAuth = authService.login(adminReq);
        assertEquals(Role.ADMIN, adminAuth.getRole());

        var salesReq = new LoginRequest();
        salesReq.setEmail("sales01@crm.example");
        salesReq.setPassword("TestSales@123");
        var salesAuth = authService.login(salesReq);
        assertEquals(Role.SALES, salesAuth.getRole());

        var supportReq = new LoginRequest();
        supportReq.setEmail("support01@crm.example");
        supportReq.setPassword("TestSupport@123");
        var supportAuth = authService.login(supportReq);
        assertEquals(Role.SUPPORT, supportAuth.getRole());
    }
}
