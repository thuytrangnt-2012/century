# Shop web 2.4 (dữ liệu mẫu tự viết)

> Bản nháp, cần người đọc duyệt trước khi công bố.
> Không dùng model (kill switch is on). Nội dung là tiêu đề commit xếp theo loại.

## Thay đổi phá tương thích

- feat(api)!: remove the v1 orders endpoint (c93a551)

## Tính năng mới

- feat(cart): add discount code field at checkout (1f0a9c2)

## Sửa lỗi

- fix(cart): total not updated after removing an item (7be4d10)
- fix(auth): session expired after 5 minutes instead of 30 (0d7e8f3)

---
Cấu hình v2, model claude-sonnet-5-6, run `b560cb55`. Thấy sai? [Gửi góp ý](https://github.com/thuytrangnt-2012/century/issues/new?title=G%C3%B3p+%C3%BD+release+notes%2C+run+b560cb55).
