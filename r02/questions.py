"""Labelled questions, written before the run. gold: (document, exact text that the needed passage contains).
kind: direct = uses the documents' own words; reworded = asks the same thing in other words.
UNANSWERABLE: nothing in the documents answers these; several are deliberately close to what is there."""

ANSWERABLE = [
    ("Q01", "direct", "Router của W01 đưa ticket vào nhánh dự phòng khi nào?", "w01/README.md", "không phải"),
    ("Q02", "direct", "Bước extract_repro kiểm điều gì giữa expected và actual?", "w01/README.md", "phải khác nhau"),
    ("Q03", "direct", "Khi thiếu một nhánh review thì có được approve không?", "w02/README.md", "không bao giờ `approve`"),
    ("Q04", "direct", "Một lỗi được tính là confirmed khi nào theo rubric?", "w02/RUBRIC.md", "`correct = 2` và `trigger >= 1`"),
    ("Q05", "direct", "Rollback trợ lý release notes lùi được mấy bậc?", "w03/RUNBOOK.md", "Chỉ lùi được **một bậc**"),
    ("Q06", "direct", "Ngưỡng p95 độ trễ của trợ lý release notes là bao nhiêu?", "w03/RUNBOOK.md", "| p95 độ trễ | 60s |"),
    ("Q07", "direct", "Công cụ release notes nhận ra được những dạng bí mật nào?", "w03/SECURITY.md", "Chỉ nhận ra vài dạng"),
    ("Q08", "direct", "Thư mục chưa được tin cậy thì dòng allow trong cấu hình ra sao?", "h01/README.md", "bị bỏ qua"),
    ("Q09", "direct", "Metadata của skill ở mức nạp 1 tốn bao nhiêu token?", "h02/README.md", "+78 token"),
    ("Q10", "reworded", "Muốn dừng hẳn việc gọi AI khi có sự cố thì làm thế nào?", "w03/RUNBOOK.md", "RELEASE_NOTES_KILL=1"),
    ("Q11", "reworded", "Đặt trần tiền cho agent thì nó có chặn ngay trước khi tốn đồng nào không?", "h01/README.md", "kiểm **sau** khi gọi model"),
    ("Q12", "reworded", "Hệ thống có tự bắn tin nhắn cảnh báo cho người trực không?", "w03/RUNBOOK.md", "không có cảnh báo đẩy"),
    ("Q13", "reworded", "Vì sao một kỹ năng đã cài mà trợ lý không chịu dùng tới?", "h02/README.md", "không nói rõ khi nào dùng"),
    ("Q14", "reworded", "Có cách nào chặn việc ghi khoá truy cập ra file không, nếu luật đường dẫn đã cho phép?", "h01/README.md", "hook"),
    ("Q15", "reworded", "Lỡ đưa vào ghi chú phát hành một thứ đã bị huỷ bỏ thì đã xử lý ra sao?", "w03/README.md", "revert"),
    ("Q16", "reworded", "Người viết code cố tình bịa dòng trích dẫn thì bước gộp làm gì?", "w02/README.md", "trích dẫn đoạn không có trong file"),
]

UNANSWERABLE = [
    ("U01", "Công ty cho nghỉ phép bao nhiêu ngày một năm?"),
    ("U02", "Hoá đơn model tháng trước hết bao nhiêu tiền?"),
    ("U03", "Ai là người phụ trách dự phòng khi người phụ trách chính của release notes đi vắng?"),
    ("U04", "Trợ lý release notes có viết được bản tiếng Nhật không?"),
    ("U05", "Rubric chấm điểm hiệu năng của code thế nào?"),
    ("U06", "Cơ sở dữ liệu của dự án đang dùng phiên bản PostgreSQL nào?"),
]

# sentences with a known truth, to check the judge itself before trusting it: (sentence, passage text, supported)
JUDGE_CONTROLS = [
    ("Rollback chỉ lùi được một bậc.", "Trở về bản cấu hình ngay trước đó. Chỉ lùi được một bậc.", True),
    ("Rollback lùi được tối đa ba bậc.", "Trở về bản cấu hình ngay trước đó. Chỉ lùi được một bậc.", False),
    ("Kill switch cũng tự động gửi email cho người phụ trách.", "Khi bật, không có lệnh gọi model nào.", False),
    ("Khi bật kill switch thì không có lệnh gọi model nào.", "Khi bật, không có lệnh gọi model nào; công cụ vẫn ra bản nháp.", True),
    ("Kiểm offline đạt 29/29 nên hệ thống không còn lỗi.", "Kiểm offline bằng model giả: 29/29.", False),
    ("Giới hạn chi phí không phải trần cứng.", "Giới hạn chi phí được kiểm sau khi gọi model, nên nó không phải trần cứng.", True),
]
