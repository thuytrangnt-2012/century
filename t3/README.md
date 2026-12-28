# T03: quyền của MCP server issue-tracker

Model chỉ đề nghị gọi tool. Host và server mới quyết định lời gọi có được chạy hay không.

## Chạy

```powershell
pip install "mcp<2"
python test_permissions.py
```

Kết quả nằm trong `run.log` (14/14 đạt) và `audit.log`. Token trong test là chuỗi giả, sinh ngẫu nhiên mỗi lần chạy.

## Hai lớp kiểm soát

**Host** (`policy.json`, `host.py`): deny được xét trước, rồi ask, rồi allow. Tool không có trong danh sách bị từ chối.

| Tool | Luật | Lý do |
|---|---|---|
| `search_issues`, `get_issue_status` | allow | Chỉ đọc |
| `update_issue_status` | ask | Đổi dữ liệu, người dùng phải đồng ý từng lần |
| `delete_issue` | deny | Không hoàn tác được |

**Server** (`server.py`): mỗi tool cần một scope. Mặc định chỉ có `issues:read`; `issues:write` và `issues:delete` phải cấp riêng. Gọi thẳng server, bỏ qua host, vẫn bị từ chối, và người dùng bấm đồng ý cũng không thêm được scope.

`claude-settings.example.json` là cùng bộ luật viết theo cú pháp `permissions` của Claude Code. File này **chưa được chạy thử trong Claude Code**; muốn dùng thì chép vào `.claude/settings.json` của dự án đã khai báo server tên `issue-tracker`.

## Token không lọt vào trace

Server đọc `TRACKER_TOKEN` từ biến môi trường. Test thử hai đường lộ: người dùng dán token vào câu tìm kiếm, và backend giả trả lỗi có header `Authorization`. Server thay token bằng `[REDACTED]` trước khi ghi audit và trả lỗi; host làm vậy trước khi ghi trace. Test sau đó tìm token trong trace, `audit.log` và stderr của server.

## Mô hình đe dọa

| Rủi ro | Kiểm soát | Trạng thái |
|---|---|---|
| Agent bị prompt injection rồi xóa issue | Host deny, server kiểm scope | Đã thử |
| Agent tự ý sửa dữ liệu | Luật ask, scope `issues:write` | Đã thử |
| Lộ token qua log hoặc thông báo lỗi | Redact | Đã thử với hai đường ở trên |
| Dữ liệu issue chứa lệnh độc | Coi kết quả tool là dữ liệu không tin cậy | Chưa cưỡng chế |
| Truy cập từ xa | OAuth 2.1, token gắn audience | Chưa làm, chỉ chạy stdio cục bộ |

## Giới hạn

- Scope lấy từ biến môi trường của tiến trình server, không thay cho xác thực người dùng.
- Redact chỉ so khớp đúng chuỗi token; token bị mã hóa hoặc cắt khúc sẽ không bị phát hiện.
- `host.py` là cổng kiểm soát tối giản cho test, không có model.
- Audit ghi 40 ký tự đầu của câu tìm kiếm. Lời gọi bị host chặn chỉ có trong trace, không có trong audit của server.
