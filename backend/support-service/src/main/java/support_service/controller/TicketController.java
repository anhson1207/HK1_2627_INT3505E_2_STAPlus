package support_service.controller;

import org.springframework.data.domain.Page;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import support_service.dto.request.TicketFilterRequest;
import support_service.dto.request.TicketRequest;
import support_service.model.Ticket;
import support_service.service.TicketService;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/tickets")
public class TicketController {
    private final TicketService ticketService;

    public TicketController(TicketService ticketService) {
        this.ticketService = ticketService;
    }

    private Long resolveUserId(Long headerId) {
        return (headerId != null && headerId > 0) ? headerId : 1L;
    }

    private boolean isSupport(String role) {
        return "SUPPORT".equalsIgnoreCase(role);
    }

    private boolean isAdminOrManager(String role) {
        return "ADMIN".equalsIgnoreCase(role) || "MANAGER".equalsIgnoreCase(role);
    }

    private Long resolveScopedSupportId(Long currentUserId, String currentUserRole) {
        return isSupport(currentUserRole) ? resolveUserId(currentUserId) : null;
    }

    @GetMapping
    public ResponseEntity<Page<Ticket>> getTickets(
            @ModelAttribute TicketFilterRequest filterRequest,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        if (isSupport(currentUserRole)) {
            filterRequest.setUnassigned(null);
            filterRequest.setSupportId(resolveUserId(currentUserId));
        }
        return ResponseEntity.ok(ticketService.getTicketsBySupportId(filterRequest));
    }

    @GetMapping("/{ticketId}")
    public ResponseEntity<Ticket> getTicket(
            @PathVariable Long ticketId,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        return ResponseEntity.ok(
                ticketService.getTicketByIdAndSupportId(ticketId, resolveScopedSupportId(currentUserId, currentUserRole))
        );
    }

    @GetMapping("/unassigned")
    public ResponseEntity<List<Ticket>> getUnassignedTickets() {
        return ResponseEntity.ok(ticketService.getUnassignedTickets());
    }

    @GetMapping("/customer/{customerId}")
    public ResponseEntity<List<Ticket>> getTicketsByCustomer(@PathVariable Long customerId) {
        return ResponseEntity.ok(ticketService.getTicketsByCustomerId(customerId));
    }

    @PostMapping
    public ResponseEntity<Ticket> createTicket(
            @RequestBody TicketRequest request,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        Long actorId = resolveUserId(currentUserId);
        if (isSupport(currentUserRole) && request.getSupportId() == null) {
            request.setSupportId(actorId);
        }
        Ticket t = ticketService.createTicket(request, actorId);
        return ResponseEntity.status(HttpStatus.CREATED).body(t);
    }

    @PutMapping("/{ticketId}")
    public ResponseEntity<Ticket> updateTicket(
            @PathVariable Long ticketId,
            @RequestBody TicketRequest request,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        return ResponseEntity.ok(
                ticketService.updateTicket(ticketId, request, resolveScopedSupportId(currentUserId, currentUserRole))
        );
    }

    @PatchMapping("/{ticketId}")
    public ResponseEntity<Ticket> patchTicket(
            @PathVariable Long ticketId,
            @RequestBody TicketRequest request,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        Long actorId = resolveUserId(currentUserId);
        return ResponseEntity.ok(
                ticketService.patchTicket(ticketId, request, actorId, resolveScopedSupportId(currentUserId, currentUserRole))
        );
    }

    @PatchMapping("/{ticketId}/status")
    public ResponseEntity<Ticket> updateTicketStatus(
            @PathVariable Long ticketId,
            @RequestBody(required = false) Map<String, String> body,
            @RequestParam(required = false) String status,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        String newStatus = (body != null && body.containsKey("status")) ? body.get("status") : status;
        TicketRequest request = new TicketRequest();
        request.setStatus(newStatus);
        return ResponseEntity.ok(
                ticketService.patchTicket(ticketId, request, resolveUserId(currentUserId), resolveScopedSupportId(currentUserId, currentUserRole))
        );
    }

    @PatchMapping("/{ticketId}/assign")
    public ResponseEntity<Ticket> assignTicketAlias(
            @PathVariable Long ticketId,
            @RequestBody(required = false) Map<String, Object> body,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        if (currentUserRole != null && !currentUserRole.isBlank() && !isAdminOrManager(currentUserRole)) {
            throw new org.springframework.web.server.ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Chỉ Quản trị viên hoặc Quản lý mới có quyền phân công Ticket.");
        }

        Long supportId = null;
        String assignedTo = null;
        if (body != null) {
            Object supportIdObj = body.get("supportId");
            if (supportIdObj instanceof Number n) {
                supportId = n.longValue();
            } else if (supportIdObj instanceof String s && !s.isBlank()) {
                try {
                    supportId = Long.parseLong(s.trim());
                } catch (NumberFormatException ignored) {
                }
            }
            if (body.get("assignedTo") instanceof String assignedStr) {
                assignedTo = assignedStr;
            }
        }
        return ResponseEntity.ok(
                ticketService.assignTicketByManager(ticketId, supportId, assignedTo, resolveUserId(currentUserId))
        );
    }

    @PostMapping("/auto-assign")
    @SuppressWarnings("unchecked")
    public ResponseEntity<Map<String, Object>> autoAssignTickets(
            @RequestBody(required = false) Map<String, Object> body,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        if (currentUserRole != null && !currentUserRole.isBlank() && !isAdminOrManager(currentUserRole)) {
            throw new org.springframework.web.server.ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Chỉ Quản trị viên hoặc Quản lý mới có quyền phân bổ Ticket tự động.");
        }

        List<Map<String, Object>> agents = body != null && body.get("agents") instanceof List<?> list
                ? (List<Map<String, Object>>) list
                : List.of();

        return ResponseEntity.ok(
                ticketService.autoAssignUnassignedTickets(agents, resolveUserId(currentUserId))
        );
    }

    @DeleteMapping("/{ticketId}")
    public ResponseEntity<Void> deleteTicket(
            @PathVariable Long ticketId,
            @RequestHeader(value = "X-User-Id", required = false) Long currentUserId,
            @RequestHeader(value = "X-User-Role", required = false) String currentUserRole) {

        ticketService.deleteTicket(ticketId, resolveScopedSupportId(currentUserId, currentUserRole));
        return ResponseEntity.noContent().build();
    }
}
