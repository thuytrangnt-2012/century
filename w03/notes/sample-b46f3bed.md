# Shop web 2.4 (dữ liệu mẫu tự viết)

> Bản nháp, cần người đọc duyệt trước khi công bố.

## Thay đổi phá tương thích

- Gỡ bỏ endpoint đơn hàng v1 của API. Các ứng dụng còn gọi endpoint này sẽ không hoạt động nữa. (c93a551)

## Tính năng mới

- Thêm ô nhập mã giảm giá ở bước thanh toán. (1f0a9c2)

## Sửa lỗi

- Sửa lỗi tổng tiền giỏ hàng không cập nhật sau khi xóa sản phẩm. (7be4d10)
- Sửa lỗi phiên đăng nhập hết hạn sau 5 phút thay vì 30 phút. (0d7e8f3)

---
Cấu hình v3, model claude-sonnet-5-6, run `b46f3bed`. Thấy sai? [Gửi góp ý](https://github.com/thuytrangnt-2012/century/issues/new?title=G%C3%B3p+%C3%BD+release+notes%2C+run+b46f3bed).
