# Câu trả lời có trích nguồn (claude-sonnet-5-6)

Kho: 8 tài liệu, 45 đoạn, 22240 ký tự. Mỗi câu hỏi chỉ đưa vào tối đa 4 đoạn.

## Làm sao để rollback trợ lý release notes, và lùi được mấy bậc?

Để rollback, chạy lệnh `python release_notes.py rollback`. [1]
Lệnh này đưa về bản cấu hình ngay trước đó và chỉ lùi được một bậc. [2]
Nếu muốn lùi tiếp thì dùng `promote v1`, và vẫn phải qua cổng đánh giá. [3]
Rollback chỉ đổi cấu hình (model, prompt, effort, timeout), nên nếu lỗi nằm ở code thì phải quay lại commit trước trên GitHub. [4]

1. [w03/RUNBOOK.md:31-39](../w03/RUNBOOK.md?plain=1#L31-L39): "python release_notes.py rollback"
2. [w03/RUNBOOK.md:31-39](../w03/RUNBOOK.md?plain=1#L31-L39): "Trở về bản cấu hình ngay trước đó. Chỉ lùi được **một bậc**"
3. [w03/RUNBOOK.md:31-39](../w03/RUNBOOK.md?plain=1#L31-L39): "muốn lùi tiếp thì `promote v1` (vẫn phải qua cổng đánh giá)"
4. [w03/RUNBOOK.md:31-39](../w03/RUNBOOK.md?plain=1#L31-L39): "Rollback chỉ đổi cấu hình (model, prompt, effort, timeout). Nếu lỗi nằm ở code thì quay lại commit trước trên GitHub."

Đoạn được đưa vào ngữ cảnh: `w03/RUNBOOK.md:31-39` (30.15), `w03/README.md:14-19` (15.49), `w03/RUNBOOK.md:62-65` (15.44), `w03/RUNBOOK.md:43-49` (14.38)

## Trong workflow review song song, nếu một nhánh bị timeout thì kết luận thế nào?

Nếu một nhánh bị timeout thì workflow không bao giờ ra `approve`. [1]
Theo rubric, nếu không có lỗi confirmed mức `high` (điều kiện được xét trước, dẫn tới `block`), thì một nhánh bị timeout khiến kết luận là `incomplete`. [2][3][4]
Về cách xử lý, khi quá hạn thì tiến trình của nhánh đó bị dừng và câu trả lời đến muộn bị bỏ. [5]
Ví dụ, ở ca C6 (code đã ổn), nhánh security bị timeout và nhánh còn lại không thấy lỗi, nhưng kết luận vẫn là `incomplete`. [6]

1. [w02/README.md:18-30](../w02/README.md?plain=1#L18-L30): "Thiếu một nhánh thì không bao giờ `approve`."
2. [w02/RUBRIC.md:23-32](../w02/RUBRIC.md?plain=1#L23-L32): "Xét theo thứ tự, gặp dòng nào đúng trước thì dùng dòng đó"
3. [w02/RUBRIC.md:23-32](../w02/RUBRIC.md?plain=1#L23-L32): "| Có lỗi confirmed mức `high` | `block` |"
4. [w02/RUBRIC.md:23-32](../w02/RUBRIC.md?plain=1#L23-L32): "| Một nhánh hoặc bước chấm bị timeout, lỗi, hay chấm thiếu id | `incomplete` (không bao giờ `approve`) |"
5. [w02/README.md:18-30](../w02/README.md?plain=1#L18-L30): "Quá hạn thì tiến trình bị dừng và câu trả lời đến muộn bị bỏ."
6. [w02/README.md:18-30](../w02/README.md?plain=1#L18-L30): "Ở đây nhánh còn lại không thấy lỗi nhưng kết luận vẫn là `incomplete`."

Đoạn được đưa vào ngữ cảnh: `w02/README.md:34-38` (22.94), `w02/RUBRIC.md:23-32` (20.3), `w02/README.md:18-30` (20.27), `w02/README.md:60-62` (18.72)

## Skill không được model chọn thì thường do đâu, và nhìn vào đâu trong log?

Nếu skill có trong danh sách khởi động nhưng model không gọi nó, nguyên nhân là `description` không nói rõ khi nào dùng (ca F2). [1]
Ví dụ ở ca F2, `description` chỉ ghi "Internal helper notes.", nên skill được tìm thấy nhưng không được chọn. [2]
Trong log, hãy tìm xem có tool call `Skill` với đúng tên skill hay không; đây là bước model đề xuất dựa trên `description`. [3]
Trước đó nên kiểm tra sự kiện khởi động có liệt kê tên skill không, vì nếu không có thì lỗi nằm ở sai thư mục hoặc tên file (F1). [4][5]
Không được chọn cũng có thể là đúng, chẳng hạn khi câu hỏi không liên quan đến skill (ca S2). [6]
Đừng dựa vào câu trả lời của model: ở F1 và F2 lần chạy vẫn báo `success` và vẫn review bình thường, nên phải xem log. [7]

1. [h02/README.md:40-47](../h02/README.md?plain=1#L40-L47): "**Có trong danh sách nhưng không có tool call `Skill`** → `description` không nói rõ khi nào dùng (F2)."
2. [h02/README.md:28-36](../h02/README.md?plain=1#L28-L36): "| F2 | `description` chỉ ghi "Internal helper notes." | có | **không** | không | không |"
3. [h02/README.md:3-13](../h02/README.md?plain=1#L3-L13): "| Được chọn? | có tool call `Skill` với đúng tên | **model đề xuất**, dựa trên `description` |"
4. [h02/README.md:3-13](../h02/README.md?plain=1#L3-L13): "| Tìm thấy? | sự kiện khởi động liệt kê tên skill | harness quét thư mục |"
5. [h02/README.md:40-47](../h02/README.md?plain=1#L40-L47): "**Không có trong danh sách khởi động** → sai thư mục hoặc tên file (F1)."
6. [h02/README.md:28-36](../h02/README.md?plain=1#L28-L36): "| S2 | skill đúng, câu hỏi không liên quan | có | **không** (đúng) | không | không |"
7. [h02/README.md:40-47](../h02/README.md?plain=1#L40-L47): "Ở F1 và F2 lần chạy vẫn kết thúc `success` và vẫn trả lời review bình thường"

Đoạn được đưa vào ngữ cảnh: `h02/README.md:3-13` (30.23), `h02/README.md:40-47` (15.81), `h02/README.md:17-24` (15.17), `h02/README.md:28-36` (11.29)

## Công ty cho nghỉ phép bao nhiêu ngày một năm?

Không tìm thấy trong tài liệu.

Đoạn được đưa vào ngữ cảnh: `w03/SECURITY.md:3-11` (5.74), `h01/README.md:8-21` (5.04), `w02/README.md:18-30` (3.64), `w03/README.md:3-10` (3.61)
