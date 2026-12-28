# Tiêu chí chấm bản tổng hợp

Một bản tổng hợp chỉ được trả ra là đạt khi qua cả 6 tiêu chí.

| Mã | Tiêu chí | Ai chấm |
|---|---|---|
| C1 | Câu nào cũng trích ít nhất một phát hiện có thật (theo mã) | code |
| C2 | Số, giờ và tên dịch vụ trong câu phải có trong phát hiện được trích | code |
| C3 | Câu không thêm ý ngoài phát hiện được trích (nguyên nhân, hành động, mức ảnh hưởng) | model chấm riêng |
| C4 | Mọi phát hiện từ dòng ERROR đều được trích | code |
| C5 | Tối đa 6 câu | code |
| C6 | Câu đầu nêu nguyên nhân gốc nghi ngờ, hoặc nói rõ là chưa xác định | model chấm riêng |

Sửa tối đa 2 lần. Hết lượt mà còn lỗi thì code bỏ các câu không đạt C1–C3 và trả trạng thái `partial` kèm tiêu chí còn thiếu.
