
package auth_service.repository;

import auth_service.entity.User;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface UserRepository extends JpaRepository<User, Long> {

 Optional<User> findByEmail(String email);

 Optional<User> findByEmailIgnoreCase(String email);

 Optional<User> findByUsernameIgnoreCase(String username);

 boolean existsByEmail(String email);

 boolean existsByEmailIgnoreCase(String email);

 boolean existsByUsername(String username);

 long countByRoleAndStatus(auth_service.entity.Role role, auth_service.entity.UserStatus status);

 @Lock(LockModeType.PESSIMISTIC_WRITE)
 @Query("SELECT u FROM User u WHERE LOWER(u.email) = LOWER(:email)")
 Optional<User> findByEmailForUpdate(
         @Param("email") String email
 );

 @Query("SELECT u FROM User u WHERE u.status = :status AND u.role IS NOT NULL " +
        "AND (:search IS NULL OR :search = '' " +
        "     OR LOWER(COALESCE(u.fullName, '')) LIKE LOWER(CONCAT('%', :search, '%')) " +
        "     OR LOWER(u.username) LIKE LOWER(CONCAT('%', :search, '%')) " +
        "     OR LOWER(u.email) LIKE LOWER(CONCAT('%', :search, '%')) " +
        "     OR LOWER(COALESCE(u.department, '')) LIKE LOWER(CONCAT('%', :search, '%'))) " +
        "ORDER BY COALESCE(u.fullName, u.username) ASC")
 java.util.List<User> searchColleagues(
         @Param("status") auth_service.entity.UserStatus status,
         @Param("search") String search
 );
}
