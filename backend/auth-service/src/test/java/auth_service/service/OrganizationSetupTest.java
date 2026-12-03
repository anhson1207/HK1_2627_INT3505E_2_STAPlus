package auth_service.service;

import auth_service.dto.request.InitializeSetupRequest;
import auth_service.entity.Organization;
import auth_service.repository.*;
import auth_service.service.impl.OrganizationServiceImpl;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.server.ResponseStatusException;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrganizationSetupTest {
    private final OrganizationRepository organizations = mock(OrganizationRepository.class);
    private final UserRepository users = mock(UserRepository.class);
    private final OrganizationServiceImpl service = new OrganizationServiceImpl(organizations, users,
            mock(CompanyInvitationRepository.class), mock(PasswordEncoder.class), mock(AuditLogService.class));

    @Test
    void initializedInstallationCannotCreateAnotherCompany() {
        when(organizations.findFirstByOrderByIdAsc()).thenReturn(Optional.of(
                Organization.builder().setupCompleted(true).build()));
        var error = assertThrows(ResponseStatusException.class,
                () -> service.initializeSetup(new InitializeSetupRequest()));
        assertEquals(409, error.getStatusCode().value());
        verifyNoInteractions(users);
        verify(organizations, never()).save(any());
    }

    @Test
    void existingUsersCannotBeTakenOverWithoutRecoveryToken() {
        when(organizations.findFirstByOrderByIdAsc()).thenReturn(Optional.empty());
        when(users.count()).thenReturn(1L);
        var error = assertThrows(ResponseStatusException.class,
                () -> service.initializeSetup(new InitializeSetupRequest()));
        assertEquals(403, error.getStatusCode().value());
        verify(users, never()).save(any());
        verify(organizations, never()).save(any());
    }
}
