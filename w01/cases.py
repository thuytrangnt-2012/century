"""Nine made-up support tickets. Labels (route, expected_stop) written before any run."""

TICKETS = [
    ("K1", "bug", "Người dùng bấm nút Thanh toán hai lần liên tiếp thì bị trừ tiền hai lần. "
     "Xảy ra khi mạng chậm, nút không bị disable sau lần bấm đầu."),
    ("K2", "bug", "App crash ngay khi mở màn hình Lịch sử đơn hàng, chỉ xảy ra với tài khoản không có đơn nào."),
    ("K3", "feature", "Khách muốn lọc danh sách sản phẩm theo khoảng giá (từ - đến), hiện chỉ lọc được theo danh mục."),
    ("K4", "feature", "Thêm nút 'Lưu địa chỉ này' khi khách nhập địa chỉ giao hàng mới, để lần sau không phải nhập lại."),
    ("K5", "bug", "Mã giảm giá SALE20 áp dụng được cho đơn dưới 100k, trong khi điều kiện ghi là đơn từ 200k trở lên."),
    ("K6", "question", "Ứng dụng có hỗ trợ đăng nhập bằng vân tay trên điện thoại Android cũ không?"),
    ("K7", "feature", "Khi huỷ đơn, hệ thống nên gửi email xác nhận huỷ cho khách, hiện không gửi gì cả."),
    ("K8", "question", "Cho mình hỏi công ty có chương trình cộng tác viên bán hàng không?"),
    ("K9", "bug", "Giỏ hàng hiển thị đúng 3 món nhưng khi thanh toán chỉ tính tiền 2 món, món thứ 3 bị bỏ qua."),
]
