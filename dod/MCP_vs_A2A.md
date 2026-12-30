# AG 14: MCP khi nào, A2A khi nào, và tin nhắn từ agent khác là dữ liệu không tin cậy

## Hai việc khác nhau

| | MCP (Model Context Protocol) | A2A (Agent-to-Agent) |
|---|---|---|
| Nối cái gì với cái gì | Một agent (model) với **công cụ/dữ liệu** không phải agent: issue tracker, file, API | Một agent với **agent khác**, mỗi bên có model và mục tiêu riêng |
| Ai giữ trạng thái hội thoại | Server MCP không có hội thoại, chỉ trả kết quả cho mỗi lời gọi tool | Mỗi agent giữ hội thoại, kế hoạch của riêng nó |
| Bài đã làm | [T02](../t2) (server `issue-tracker`, tool/resource/prompt), [T03](../t3) (quyền, token, redact) | [M01](../m01)-[M03](../m03) (nhiều phiên Claude làm việc chung), [O01](../o01), [O03](../o03) (điều phối viên với worker) |
| Hỏi gì để chọn | "Cái bên kia có phải một chương trình cung cấp dữ liệu/hành động, không tự lập kế hoạch?" | "Cái bên kia có tự suy luận, tự quyết định bước tiếp theo không?" |

Trong dự án này **không có A2A thật** theo nghĩa hai agent độc lập nói chuyện qua một giao thức chuẩn (Agent2Agent). M01-M03 và O01-O03 là nhiều phiên hoặc nhiều lượt gọi **cùng một chương trình điều phối** triệu tập, không phải hai agent của hai hệ thống khác nhau tự thương lượng. Nếu sau này cần ghép với agent của một đội khác (ví dụ agent CI của team khác), đó mới là lúc cần A2A thật, với danh tính và hợp đồng giữa hai bên.

## Vì sao MCP ở đây, không phải tự viết kết nối riêng

- **T02:** issue tracker là dữ liệu + hành động (tìm, đọc, đổi trạng thái, xoá issue), không tự ra quyết định. Gói thành MCP server cho phép nhiều client (agent CLI, agent khác, người dùng IDE) dùng chung một chỗ áp luật, thay vì mỗi client tự viết lại cách gọi API và cách giới hạn quyền.
- **T03:** vì MCP server là nơi giữ bí mật (token) và luật phân quyền (scope), tách khỏi model, nên bị prompt injection không tự nhiên có quyền xoá issue — server từ chối dù host có lỡ cho qua.

## Mỗi tin nhắn từ agent khác là dữ liệu không tin cậy

Áp dụng từ M01-M03 (nhiều agent cùng sửa code) và O01/O03 (worker báo cáo về cho điều phối viên/bước tổng hợp):

| Bài | Nơi áp dụng | Cách làm |
|---|---|---|
| [M03](../m03) | Hai đề xuất A và B từ hai agent khác nhau | Agent tích hợp không tin lời khai: mỗi quyết định phải trích đúng câu trong RULES.md hoặc một test, code kiểm lại câu trích có thật (`test_checks.py`) |
| [M02](../m02) | Agent con tự báo `status`, `evidence` | Code không tin `tests_fixed` agent con khai; tự chạy lại test để xác nhận, kiểm trích dẫn đúng dòng |
| [O03](../o03) | Mỗi worker nêu phát hiện kèm dòng log | Code từ chối dòng log bịa, số không có trong log (`aggregate.py`); worker hỏng hoặc trả dữ liệu sai bị bắt và cho làm lại, không được tin thẳng |
| [T02/T03](../t3) | Backend MCP trả lỗi có thể chứa token | Redact trước khi tin nội dung, không in thẳng ra audit hay trace |

Quy tắc chung rút ra: **không có bước nào trong các bài trên tin thẳng nội dung mà agent/worker/server khác trả về**. Luôn có một bước code kiểm lại (trích dẫn có thật, test có pass, dữ liệu có khớp log) trước khi dùng kết quả đó để quyết định hoặc báo cáo tiếp. Đây là lý do T03 không cho người dùng tự thêm scope chỉ bằng cách đồng ý, và M03/O03 không gộp thẳng báo cáo của agent con vào bản cuối.
