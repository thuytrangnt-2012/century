# T03: quyền của MCP server issue-tracker

Model chỉ đề nghị gọi tool. Host và server mới quyết định lời gọi có được chạy hay không.

## Chạy

```powershell
pip install "mcp<2"
python test_permissions.py
```

Kết quả nằm trong `run.log` (17/17 đạt), `audit.log` và `token_evidence.md`. Token trong test là chuỗi giả, sinh ngẫu nhiên mỗi lần chạy.

## Ảnh bằng chứng theo từng mục

Ba ảnh chụp từ cùng một lần chạy (`run.log`). Chạy lại: `python test_permissions.py`, rồi `python show.py 1`, `2` hoặc `3`.

### Mục 1: quyền tối thiểu, có luật allow / ask / deny

![Luật allow, ask, deny và kết quả từng lời gọi](evidence-1-permissions.png)

### Mục 2: test gọi bị từ chối đạt

![Lời gọi bị server từ chối và dòng deny trong audit](evidence-2-deny.png)

### Mục 3: token không xuất hiện trong trace

![Kết quả quét token và các chỗ đã che](evidence-3-token.png)

## Hai lớp kiểm soát

**Host** (`policy.json`, `host.py`): deny được xét trước, rồi ask, rồi allow. Tool không có trong danh sách bị từ chối.

| Tool | Luật | Lý do |
|---|---|---|
| `search_issues`, `get_issue_status` | allow | Chỉ đọc |
| `update_issue_status` | ask | Đổi dữ liệu, người dùng phải đồng ý từng lần |
| `delete_issue` | deny | Không hoàn tác được |

**Server** (`server.py`): mỗi tool cần một scope. Mặc định chỉ có `issues:read`; `issues:write` và `issues:delete` phải cấp riêng. Gọi thẳng server, bỏ qua host, vẫn bị từ chối, và người dùng bấm đồng ý cũng không thêm được scope.

## Token không lọt vào trace

Server đọc `TRACKER_TOKEN` từ biến môi trường. Server thay token bằng `[REDACTED]` trước khi ghi audit và trả lỗi; host làm vậy trước khi ghi trace.

Test đưa token vào ba đường lộ: dán token vào câu tìm kiếm, token nằm vắt qua mốc cắt 40 ký tự của audit, và backend giả trả lỗi có header `Authorization`. Một bước đối chứng gọi backend không qua bước che để xác nhận lỗi gốc thật sự chứa token. Sau đó test quét trace của host, `audit.log`, mọi phản hồi tool mà model sẽ đọc và stderr của server, tìm cả token đầy đủ lẫn từng mảnh 8 ký tự.

Số liệu của lần chạy gần nhất và các dòng đã bị che nằm trong [`token_evidence.md`](token_evidence.md). Đã thử thêm một lần với hàm `redact` bị tắt: test còn 13/17 và báo token xuất hiện trong trace, audit và phản hồi tool.

## Mô hình đe dọa

| Rủi ro | Kiểm soát | Trạng thái |
|---|---|---|
| Agent bị prompt injection rồi xóa issue | Host deny, server kiểm scope | Đã thử |
| Agent tự ý sửa dữ liệu | Luật ask, scope `issues:write` | Đã thử |
| Lộ token qua log hoặc thông báo lỗi | Redact | Đã thử với ba đường ở trên |
| Dữ liệu issue chứa lệnh độc | Coi kết quả tool là dữ liệu không tin cậy | Chưa cưỡng chế |
| Truy cập từ xa | OAuth 2.1, token gắn audience | Chưa làm, chỉ chạy stdio cục bộ |

## Giới hạn

- Scope lấy từ biến môi trường của tiến trình server, không thay cho xác thực người dùng.
- Redact chỉ so khớp đúng chuỗi token; token bị mã hóa hoặc cắt khúc sẽ không bị phát hiện.
- `host.py` là cổng kiểm soát tối giản cho test, không có model.
- Audit ghi 40 ký tự đầu của câu tìm kiếm. Lời gọi bị host chặn chỉ có trong trace, không có trong audit của server.
