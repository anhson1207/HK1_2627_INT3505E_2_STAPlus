package chat_service.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ChatUserResponse {
    private Long id;
    private String username;
    private String fullName;
    private String email;
    private String role;
    private String status;
    private String department;
    private String avatarUrl;
}

