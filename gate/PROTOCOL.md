# Luật đánh giá (viết trước khi chạy model)

Câu hỏi: khi log quá lớn để một agent đọc hết trong ngân sách, điều phối có thắng cách đơn giản hơn không?

- **Dữ liệu:** 8 sự cố mới ([incidents.py](incidents.py)), mỗi dịch vụ khoảng 250 dòng log, sinh bằng seed cố định. Có lỗi nền lặp lại để dòng ERROR không tự chỉ ra đáp án.
- **Ngân sách:** mỗi cách được đưa tối đa 13.000 token log (ước tính 4 ký tự = 1 token) cho một sự cố, khoảng 3 trong 5 dịch vụ. Token thật đo được cũng được báo.
- **Ba cách:**
  - `tail`: một agent đọc các dòng mới nhất vừa ngân sách.
  - `dedupe`: một agent, code gộp các dòng cùng khuôn trước, rồi cắt cho vừa ngân sách.
  - `orchestrator`: worker của dịch vụ báo động, điều phối viên chọn 2 dịch vụ nữa chạy song song, rồi tổng hợp.
- **Chấm:** đúng khi trùng cả dịch vụ gây lỗi và loại nguyên nhân.
- **Điều phối thắng** chỉ khi đúng nhiều hơn **cả hai** cách kia.
- Chạy một lần. Không sửa sự cố, prompt hay ngân sách sau khi xem kết quả.
- **Thử gây lỗi** (chạy riêng): cho worker hỏng, hệ phải chuyển sang `dedupe` và ghi trạng thái `fallback`.

## Sửa sau lần chạy đầu

Lần đầu ([run-1.log](run-1.log)) đặt ngân sách 13.000 trong khi log đầy đủ chỉ khoảng 14.400 token, nên một agent đọc được gần 90%: điều kiện "log quá lớn" không xảy ra. Đổi ngân sách thành **9.000** (đúng 3 trong 5 dịch vụ), có test kiểm. Sự cố và prompt giữ nguyên, chạy lại một lần.
