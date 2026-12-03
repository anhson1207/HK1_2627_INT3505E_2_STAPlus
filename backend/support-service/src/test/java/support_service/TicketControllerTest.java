package support_service;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
public class TicketControllerTest {

    @Autowired
    private WebApplicationContext webApplicationContext;

    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        this.mockMvc = MockMvcBuilders.webAppContextSetup(webApplicationContext).build();
    }

    @Test
    void testCreateGetAndDeleteTicket() throws Exception {
        String json = """
            {
                "subject": "System Integration Error",
                "description": "Unable to connect to gateway",
                "priority": "HIGH",
                "status": "OPEN",
                "supportId": 1
            }
            """;

        mockMvc.perform(post("/tickets")
                        .header("X-User-Id", "1")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.subject").value("System Integration Error"))
                .andExpect(jsonPath("$.priority").value("HIGH"));

        mockMvc.perform(get("/tickets")
                        .header("X-User-Id", "1")
                        .header("X-User-Role", "ADMIN"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content").isArray());
    }

    @Test
    void supportRoleOnlySeesOwnAssignedTickets() throws Exception {
        mockMvc.perform(post("/tickets")
                        .header("X-User-Id", "1")
                        .header("X-User-Role", "ADMIN")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                    "subject": "Ticket Support 12",
                                    "description": "Assigned to 12",
                                    "priority": "HIGH",
                                    "status": "OPEN",
                                    "supportId": 12
                                }
                                """))
                .andExpect(status().isCreated());

        mockMvc.perform(post("/tickets")
                        .header("X-User-Id", "1")
                        .header("X-User-Role", "ADMIN")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                    "subject": "Ticket Support 13",
                                    "description": "Assigned to 13",
                                    "priority": "LOW",
                                    "status": "OPEN",
                                    "supportId": 13
                                }
                                """))
                .andExpect(status().isCreated());

        // Support 12 sees ONLY supportId=12 even if passing ?supportId=13
        mockMvc.perform(get("/tickets")
                        .param("supportId", "13")
                        .header("X-User-Id", "12")
                        .header("X-User-Role", "SUPPORT"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalElements").value(1))
                .andExpect(jsonPath("$.content[0].subject").value("Ticket Support 12"));
    }

    @Test
    void adminCanAutoAssignAndSupportCannotReassign() throws Exception {
        mockMvc.perform(post("/tickets")
                        .header("X-User-Id", "1")
                        .header("X-User-Role", "ADMIN")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                    "subject": "Unassigned Ticket A",
                                    "description": "Needs support",
                                    "priority": "HIGH",
                                    "status": "OPEN"
                                }
                                """))
                .andExpect(status().isCreated());

        // Support role cannot call auto-assign
        mockMvc.perform(post("/tickets/auto-assign")
                        .header("X-User-Id", "12")
                        .header("X-User-Role", "SUPPORT")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                    "agents": [
                                        { "id": 12, "name": "Nguyễn Hà My" },
                                        { "id": 13, "name": "Trần Quốc Bảo" }
                                    ]
                                }
                                """))
                .andExpect(status().isForbidden());

        // Admin calls auto-assign and assigns unassigned open ticket
        mockMvc.perform(post("/tickets/auto-assign")
                        .header("X-User-Id", "1")
                        .header("X-User-Role", "ADMIN")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                    "agents": [
                                        { "id": 201, "name": "Agent A" },
                                        { "id": 202, "name": "Agent B" }
                                    ]
                                }
                                """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.assignedCount").value(1))
                .andExpect(jsonPath("$.tickets[0].supportId").value(201))
                .andExpect(jsonPath("$.tickets[0].assignedTo").value("Agent A"));
    }
}
