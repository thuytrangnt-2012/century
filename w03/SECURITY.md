# Rà soát bảo mật (tự rà, chưa có người thứ hai duyệt)

| Rủi ro | Đang làm gì | Còn lại |
|---|---|---|
| Lệnh chèn trong commit message | Model không có công cụ nào; output chỉ được ghi ra file, không được chạy; schema đóng; code chặn id bịa và link lạ; ca E4 | Câu chữ sai lệch nhưng trích đúng commit vẫn lọt được, nên phải có người đọc bản nháp |
| Lộ bí mật trong commit | Che trước khi gửi model; kiểm lại output; ca E5 | Chỉ nhận ra vài dạng (token GitHub, khoá `sk-`, `AKIA`, `password=`...). Dạng khác sẽ lọt |
| Lộ thông tin cá nhân | `fetch` chỉ lấy dòng tiêu đề và dòng `BREAKING CHANGE`, không lấy tác giả; che địa chỉ email | Tên người viết trong tiêu đề commit vẫn giữ nguyên |
| Gửi dữ liệu ra ngoài | Nội dung commit được gửi tới nhà cung cấp model | Không dùng cho repo riêng khi chưa được phép |
| Khoá truy cập | Không lưu khoá nào; dùng phiên đăng nhập CLI; bỏ biến môi trường chứa khoá API trước khi gọi | Ai dùng được máy thì dùng được phiên đăng nhập |
| Công bố nhầm | Công cụ không có chức năng công bố, chỉ tạo file nháp | |
| Model bị đổi ngầm | Ghim tên model; câu trả lời từ model khác bị bỏ | Phiên bản CLI không được ghim |
