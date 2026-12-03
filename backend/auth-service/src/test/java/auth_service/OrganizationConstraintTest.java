package auth_service;

import auth_service.entity.Organization;
import auth_service.repository.OrganizationRepository;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.OptimisticLockException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.transaction.annotation.Transactional;
import java.time.LocalDateTime;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class OrganizationConstraintTest {
    @Autowired OrganizationRepository organizations;
    @Autowired EntityManagerFactory factory;

    @Test
    @Transactional
    void databaseRejectsASecondOrganization() {
        assertEquals(1, organizations.count());
        var second = Organization.builder().name("Second company").ownerUserId(999L).createdAt(LocalDateTime.now()).build();
        var error = assertThrows(DataIntegrityViolationException.class, () -> organizations.saveAndFlush(second));
        assertTrue(error.getMostSpecificCause().getMessage().toLowerCase().contains("uk_organizations_singleton"));
    }

    @Test
    void concurrentUpdatesCannotReplaceEachOthersSetup() {
        var id = organizations.findFirstByOrderByIdAsc().orElseThrow().getId();
        try (var first = factory.createEntityManager(); var second = factory.createEntityManager()) {
            first.getTransaction().begin();
            second.getTransaction().begin();
            var a = first.find(Organization.class, id);
            var b = second.find(Organization.class, id);
            a.setUpdatedAt(LocalDateTime.now());
            first.getTransaction().commit();
            b.setName("Concurrent replacement");
            assertThrows(OptimisticLockException.class, second::flush);
            second.getTransaction().rollback();
        }
    }
}
