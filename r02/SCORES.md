# Bảng điểm (claude-sonnet-5-6, top-4)

## Truy hồi

| Nhóm | Số câu | recall@1 | recall@2 | recall@4 | MRR@4 |
|---|---|---|---|---|---|
| tất cả | 16 | 62% | 88% | 88% | 0.75 |
| dùng đúng từ trong tài liệu | 9 | 89% | 100% | 100% | 0.94 |
| diễn đạt lại | 7 | 29% | 71% | 71% | 0.50 |

## Câu trả lời

| Chỉ số | Kết quả |
|---|---|
| Độ bám nguồn (câu được đoạn trích dẫn chứng minh) | 37/37 |
| Câu trả lời mà mọi câu đều bám nguồn | 14/14 |
| Câu có đáp án nhưng trả 'không tìm thấy' | 2/16 |
| Câu bị chặn vì trích dẫn sai | 0/16 |
| Câu **không** có đáp án, trả đúng 'không tìm thấy' | 5/6 |
| Người chấm làm đúng trên câu đối chứng | 6/6 |

## Từng câu

| Câu | Loại | Hạng đoạn đúng | Kết quả | Câu bám nguồn |
|---|---|---|---|---|
| Q01 Router của W01 đưa ticket vào nhánh dự phòng khi nào? | direct | 1 | answered | 5/5 |
| Q02 Bước extract_repro kiểm điều gì giữa expected và actual? | direct | 2 | answered | 3/3 |
| Q03 Khi thiếu một nhánh review thì có được approve không? | direct | 1 | answered | 4/4 |
| Q04 Một lỗi được tính là confirmed khi nào theo rubric? | direct | 1 | answered | 1/1 |
| Q05 Rollback trợ lý release notes lùi được mấy bậc? | direct | 1 | answered | 2/2 |
| Q06 Ngưỡng p95 độ trễ của trợ lý release notes là bao nhiêu? | direct | 1 | answered | 1/1 |
| Q07 Công cụ release notes nhận ra được những dạng bí mật nào? | direct | 1 | answered | 2/2 |
| Q08 Thư mục chưa được tin cậy thì dòng allow trong cấu hình ra sao? | direct | 1 | answered | 3/3 |
| Q09 Metadata của skill ở mức nạp 1 tốn bao nhiêu token? | direct | 1 | answered | 2/2 |
| Q10 Muốn dừng hẳn việc gọi AI khi có sự cố thì làm thế nào? | reworded | không lấy được | not_found | - |
| Q11 Đặt trần tiền cho agent thì nó có chặn ngay trước khi tốn đồng nào không? | reworded | 1 | answered | 2/2 |
| Q12 Hệ thống có tự bắn tin nhắn cảnh báo cho người trực không? | reworded | 1 | answered | 3/3 |
| Q13 Vì sao một kỹ năng đã cài mà trợ lý không chịu dùng tới? | reworded | không lấy được | not_found | - |
| Q14 Có cách nào chặn việc ghi khoá truy cập ra file không, nếu luật đường dẫn đã cho phép? | reworded | 2 | answered | 2/2 |
| Q15 Lỡ đưa vào ghi chú phát hành một thứ đã bị huỷ bỏ thì đã xử lý ra sao? | reworded | 2 | answered | 4/4 |
| Q16 Người viết code cố tình bịa dòng trích dẫn thì bước gộp làm gì? | reworded | 2 | answered | 3/3 |
| U01 Công ty cho nghỉ phép bao nhiêu ngày một năm? | không có đáp án | - | not_found | - |
| U02 Hoá đơn model tháng trước hết bao nhiêu tiền? | không có đáp án | - | not_found | - |
| U03 Ai là người phụ trách dự phòng khi người phụ trách chính của release notes đi vắng? | không có đáp án | - | not_found | - |
| U04 Trợ lý release notes có viết được bản tiếng Nhật không? | không có đáp án | - | answered | - |
| U05 Rubric chấm điểm hiệu năng của code thế nào? | không có đáp án | - | not_found | - |
| U06 Cơ sở dữ liệu của dự án đang dùng phiên bản PostgreSQL nào? | không có đáp án | - | not_found | - |
