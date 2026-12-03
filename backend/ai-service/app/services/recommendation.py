"""Business-rule Next Best Action recommendations (clearly separated from ML predictions)."""

from __future__ import annotations

from typing import Any


def recommend_lead_actions(
    features: dict[str, Any],
    score: int,
    priority: str,
) -> list[str]:
    """Generate actionable Vietnamese sales recommendations from Lead state & ML score."""
    actions: list[str] = []
    status = str(features.get("status") or "NEW").upper()

    if features.get("overdue_follow_up_count", 0) > 0:
        actions.append("Hoàn thành ngay các lịch chăm sóc đang quá hạn để tránh mất cơ hội.")

    if status == "NEW":
        if priority in ("VERY_HIGH", "HIGH"):
            actions.append("Liên hệ khách hàng trong ngày để xác nhận nhu cầu và giữ nhịp quan tâm.")
        else:
            actions.append("Gửi email giới thiệu sản phẩm và gọi xác nhận nhu cầu ban đầu.")
    elif status == "CONTACTED":
        if not features.get("has_budget_signal"):
            actions.append("Xác nhận ngân sách dự kiến, số lượng thiết bị và thời điểm triển khai.")
        actions.append("Đặt lịch tư vấn chi tiết hoặc gửi báo giá tham khảo để đẩy lên Đủ điều kiện.")
    elif status == "QUALIFIED":
        if score >= 60:
            actions.append("Ưu tiên chuyển đổi Lead thành Khách hàng và tạo Deal báo giá chính thức.")
        else:
            actions.append("Rà soát lại yêu cầu kỹ thuật và chốt cuộc họp đánh giá giải pháp.")

    if features.get("days_since_last_update", 0) >= 7:
        actions.append("Liên hệ lại với khách hàng do đã quá 7 ngày chưa có cập nhật mới.")

    if features.get("follow_up_count", 0) == 0:
        actions.append("Tạo lịch hẹn chăm sóc định kỳ để không bỏ sót tiến độ.")

    if not features.get("has_notes") or features.get("notes_length", 0) < 20:
        actions.append("Bổ sung ghi chú nhu cầu và ngân sách của khách hàng vào hồ sơ Lead.")

    if not actions:
        actions.append("Tiếp tục theo dõi định kỳ và cập nhật trạng thái chăm sóc.")
    return actions[:4]


def recommend_deal_actions(
    features: dict[str, Any],
    win_score: int,
    risk_level: str,
) -> list[str]:
    """Generate actionable Vietnamese sales recommendations for active Deals."""
    actions: list[str] = []
    stage = str(features.get("stage") or "NEW").upper()
    approval_status = str(features.get("discount_approval_status") or "NOT_REQUIRED").upper()

    if approval_status == "PENDING":
        actions.append("Nhắc Quản trị viên phê duyệt yêu cầu chiết khấu để không làm chậm tiến độ chốt đơn.")
    elif approval_status == "REJECTED":
        actions.append("Điều chỉnh lại mức chiết khấu hoặc đề xuất gói giá trị gia tăng thay thế.")

    if features.get("overdue_follow_up_count", 0) > 0:
        actions.append("Xử lý ngay các lịch nhắc chăm sóc quá hạn của cơ hội này.")

    if features.get("days_since_last_activity", 0) >= 14:
        actions.append("Chủ động gọi điện hoặc đặt lịch họp lại do đã lâu chưa tương tác với khách hàng.")

    if features.get("has_expected_close_date") and features.get("days_to_expected_close", 0) < 0:
        actions.append("Cập nhật lại ngày dự kiến chốt hợp đồng và rà soát vướng mắc với khách hàng.")

    if stage == "NEW":
        actions.append("Xác nhận rõ phạm vi sản phẩm, ngân sách và người ra quyết định.")
    elif stage == "QUALIFIED":
        actions.append("Chuẩn bị và gửi đề xuất/báo giá chi tiết kèm điều khoản bảo hành.")
    elif stage == "PROPOSAL":
        actions.append("Theo dõi phản hồi báo giá và hẹn buổi thương lượng điều khoản thương mại.")
    elif stage == "NEGOTIATION":
        if risk_level == "HIGH_POTENTIAL" and win_score >= 65:
            actions.append("Chốt các điều khoản cuối cùng, chuẩn bị hợp đồng và kế hoạch bàn giao cho Support.")
        else:
            actions.append("Kiểm tra rào cản về giá/tiến độ và mời quản lý hỗ trợ đàm phán nếu cần.")

    if not actions:
        actions.append("Duy trì lịch tương tác đều đặn cho đến khi chốt hợp đồng.")
    return actions[:4]
