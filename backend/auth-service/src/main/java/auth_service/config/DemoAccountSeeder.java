package auth_service.config;

import auth_service.entity.Organization;
import auth_service.entity.Role;
import auth_service.entity.User;
import auth_service.entity.UserPreference;
import auth_service.entity.UserStatus;
import auth_service.repository.OrganizationRepository;
import auth_service.repository.UserPreferenceRepository;
import auth_service.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.annotation.Order;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.LocalDateTime;
import java.util.List;

/**
 * Idempotent demo account & organization seeder.
 * Activated ONLY in demo environments via:
 *   --spring.profiles.active=demo  OR  APP_DEMO_SEED_ENABLED=true
 * Passwords are read exclusively from environment variables:
 *   DEMO_ADMIN_PASSWORD, DEMO_SALES_PASSWORD, DEMO_SUPPORT_PASSWORD.
 * Never deletes or overwrites existing records.
 */
@Slf4j
@Component
@Order(1)
@RequiredArgsConstructor
@ConditionalOnProperty(name = "app.demo-seed.enabled", havingValue = "true")
public class DemoAccountSeeder implements CommandLineRunner {

    private final UserRepository userRepository;
    private final OrganizationRepository organizationRepository;
    private final UserPreferenceRepository preferenceRepository;
    private final PasswordEncoder passwordEncoder;

    @Value("${app.demo-seed.admin-password:${DEMO_ADMIN_PASSWORD:}}")
    private String adminPassword;

    @Value("${app.demo-seed.sales-password:${DEMO_SALES_PASSWORD:}}")
    private String salesPassword;

    @Value("${app.demo-seed.support-password:${DEMO_SUPPORT_PASSWORD:}}")
    private String supportPassword;

    private record SeedUserSpec(
            String username,
            String fullName,
            String email,
            Role role,
            String department,
            String phone,
            String avatarColor
    ) {}

    private static final List<SeedUserSpec> DEMO_USERS = List.of(
            // 1 ADMIN (Owner)
            new SeedUserSpec("admin", "Nguyễn Anh Sơn", "admin@crm.example",
                    Role.ADMIN, "Ban Giám đốc", "0901234000", "007f9b"),

            // 10 SALES
            new SeedUserSpec("sales01", "Trần Minh Đức", "sales01@crm.example",
                    Role.SALES, "Kinh doanh B2B", "0902100001", "2563eb"),
            new SeedUserSpec("sales02", "Nguyễn Hoàng Nam", "sales02@crm.example",
                    Role.SALES, "Kinh doanh B2B", "0902100002", "2563eb"),
            new SeedUserSpec("sales03", "Lê Thu Trang", "sales03@crm.example",
                    Role.SALES, "Kinh doanh", "0902100003", "2563eb"),
            new SeedUserSpec("sales04", "Phạm Quang Huy", "sales04@crm.example",
                    Role.SALES, "Kinh doanh", "0902100004", "2563eb"),
            new SeedUserSpec("sales05", "Đỗ Phương Anh", "sales05@crm.example",
                    Role.SALES, "Phát triển thị trường", "0902100005", "2563eb"),
            new SeedUserSpec("sales06", "Vũ Minh Tuấn", "sales06@crm.example",
                    Role.SALES, "Phát triển thị trường", "0902100006", "2563eb"),
            new SeedUserSpec("sales07", "Bùi Ngọc Mai", "sales07@crm.example",
                    Role.SALES, "Bán hàng B2B", "0902100007", "2563eb"),
            new SeedUserSpec("sales08", "Hoàng Đức Anh", "sales08@crm.example",
                    Role.SALES, "Bán hàng B2B", "0902100008", "2563eb"),
            new SeedUserSpec("sales09", "Đặng Khánh Linh", "sales09@crm.example",
                    Role.SALES, "Kinh doanh", "0902100009", "2563eb"),
            new SeedUserSpec("sales10", "Nguyễn Thành Long", "sales10@crm.example",
                    Role.SALES, "Kinh doanh", "0902100010", "2563eb"),

            // 10 SUPPORT
            new SeedUserSpec("support01", "Nguyễn Hà My", "support01@crm.example",
                    Role.SUPPORT, "Chăm sóc khách hàng", "0903200001", "059669"),
            new SeedUserSpec("support02", "Trần Quốc Bảo", "support02@crm.example",
                    Role.SUPPORT, "Chăm sóc khách hàng", "0903200002", "059669"),
            new SeedUserSpec("support03", "Lê Thảo Nguyên", "support03@crm.example",
                    Role.SUPPORT, "Chăm sóc khách hàng", "0903200003", "059669"),
            new SeedUserSpec("support04", "Phạm Minh Khôi", "support04@crm.example",
                    Role.SUPPORT, "Hỗ trợ kỹ thuật", "0903200004", "059669"),
            new SeedUserSpec("support05", "Đỗ Ngọc Hân", "support05@crm.example",
                    Role.SUPPORT, "Hỗ trợ kỹ thuật", "0903200005", "059669"),
            new SeedUserSpec("support06", "Vũ Anh Tú", "support06@crm.example",
                    Role.SUPPORT, "Hỗ trợ kỹ thuật", "0903200006", "059669"),
            new SeedUserSpec("support07", "Bùi Thanh Hương", "support07@crm.example",
                    Role.SUPPORT, "Dịch vụ sau bán hàng", "0903200007", "059669"),
            new SeedUserSpec("support08", "Hoàng Gia Huy", "support08@crm.example",
                    Role.SUPPORT, "Dịch vụ sau bán hàng", "0903200008", "059669"),
            new SeedUserSpec("support09", "Đặng Minh Châu", "support09@crm.example",
                    Role.SUPPORT, "Dịch vụ sau bán hàng", "0903200009", "059669"),
            new SeedUserSpec("support10", "Nguyễn Hải Đăng", "support10@crm.example",
                    Role.SUPPORT, "Chăm sóc khách hàng", "0903200010", "059669")
    );

    private String resolvePasswordForRole(Role role) {
        String raw = switch (role) {
            case ADMIN -> adminPassword;
            case SALES -> salesPassword;
            case SUPPORT -> supportPassword;
            default -> "";
        };
        if (raw == null || raw.isBlank()) {
            throw new IllegalStateException("Missing required demo password environment variable for role " + role
                    + " (set DEMO_ADMIN_PASSWORD, DEMO_SALES_PASSWORD, DEMO_SUPPORT_PASSWORD).");
        }
        return raw;
    }

    @Override
    @Transactional
    public void run(String... args) {
        log.info("[DemoAccountSeeder] Checking/seeding demo organization and 21 accounts...");

        int createdUsers = 0;
        User adminUser = null;

        for (SeedUserSpec spec : DEMO_USERS) {
            User existing = userRepository.findByEmailIgnoreCase(spec.email())
                    .or(() -> userRepository.findByUsernameIgnoreCase(spec.username()))
                    .orElse(null);

            User resolved;
            if (existing == null) {
                String encodedName = URLEncoder.encode(spec.fullName(), StandardCharsets.UTF_8);
                String avatarUrl = "https://ui-avatars.com/api/?name=" + encodedName
                        + "&background=" + spec.avatarColor() + "&color=ffffff&bold=true&size=128";

                resolved = userRepository.save(User.builder()
                        .username(spec.username())
                        .fullName(spec.fullName())
                        .email(spec.email())
                        .password(passwordEncoder.encode(resolvePasswordForRole(spec.role())))
                        .role(spec.role())
                        .status(UserStatus.ACTIVE)
                        .department(spec.department())
                        .phone(spec.phone())
                        .avatarUrl(avatarUrl)
                        .createdAt(LocalDateTime.now())
                        .build());
                createdUsers++;
            } else {
                if (existing.getRole() != spec.role()) {
                    throw new IllegalStateException("Conflict: existing user " + spec.email()
                            + " has role " + existing.getRole() + ", expected " + spec.role());
                }
                resolved = existing;
            }

            if (preferenceRepository.findByUserId(resolved.getId()).isEmpty()) {
                preferenceRepository.save(UserPreference.builder()
                        .userId(resolved.getId())
                        .themeMode("light")
                        .tableDensity("comfortable")
                        .dateFormat("dd/MM/yyyy")
                        .reminderBefore("15m")
                        .build());
            }

            if (spec.role() == Role.ADMIN && adminUser == null) {
                adminUser = resolved;
            }
        }

        var existingOrg = organizationRepository.findFirstByOrderByIdAsc();
        if (existingOrg.isPresent()) {
            String existingName = existingOrg.get().getName();
            if (!"Công ty Thương mại CRM".equals(existingName)) {
                throw new IllegalStateException("Conflict: existing organization is '" + existingName
                        + "', expected 'Công ty Thương mại CRM'. Refusing to overwrite.");
            }
        } else if (adminUser != null) {
            organizationRepository.save(Organization.builder()
                    .name("Công ty Thương mại CRM")
                    .crmName("STAPlus CRM")
                    .industry("Thương mại thiết bị văn phòng và công nghệ")
                    .companySize("21 nhân viên")
                    .email("contact@crm.example")
                    .phone("024-7300-8899")
                    .website("https://crm.example")
                    .address("Tầng 12, Tòa nhà Thương mại Cầu Giấy, Hà Nội")
                    .timezone("Asia/Ho_Chi_Minh")
                    .currency("VND")
                    .dateFormat("dd/MM/yyyy")
                    .language("vi")
                    .setupCompleted(true)
                    .ownerUserId(adminUser.getId())
                    .createdAt(LocalDateTime.now())
                    .updatedAt(LocalDateTime.now())
                    .build());
            log.info("[DemoAccountSeeder] Seeded organization 'Công ty Thương mại CRM' (ownerId={})", adminUser.getId());
        }

        log.info("[DemoAccountSeeder] Complete. Created {} new user(s) (existing records preserved).", createdUsers);
    }
}
