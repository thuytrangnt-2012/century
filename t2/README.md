# T02: MCP server tìm kiếm issue

## Chạy

```powershell
pip install "mcp<2"
python client_demo.py
```

`client_demo.py` gọi `server.py` hai lần: qua stdio và qua Streamable HTTP. Kết quả chạy nằm trong `run.log`.

## Host, client, server

| Vai trò | Làm gì | Ví dụ |
|---|---|---|
| Host | Ứng dụng người dùng mở, chứa model, quyết định nối server nào và có cho gọi tool hay không | IDE có agent, ứng dụng chat trên máy |
| Client | Thành phần trong host, giữ một kết nối tới một server | `ClientSession` trong `client_demo.py` |
| Server | Cung cấp tools, resources, prompts | `server.py` ("issue-tracker") |

`client_demo.py` là script gọi thẳng server, không có model. Nó đóng vai client để kiểm tra server.

## Tools, resources, prompts

| Loại | Ai quyết định dùng | Dùng cho | Trong server này |
|---|---|---|---|
| Tool | Model | Hành động hoặc truy vấn có tham số, có thể thay đổi dữ liệu | `search_issues`, `get_issue_status`, `delete_issue` |
| Resource | Ứng dụng (host) | Dữ liệu chỉ đọc, có URI, đưa vào ngữ cảnh | `tracker://statuses` |
| Prompt | Người dùng | Mẫu yêu cầu chọn sẵn | `triage_issue` |

Vì model tự chọn tool, việc kiểm tra quyền phải nằm ở server: `delete_issue` cần scope `issues:delete`, mặc định không có. Câu "Do not delete anything" trong prompt chỉ là lời dặn, không phải rào chắn.

## stdio hay Streamable HTTP

| | stdio | Streamable HTTP |
|---|---|---|
| Ai khởi động server | Client chạy server như tiến trình con | Server chạy sẵn, client nối vào URL |
| Vị trí | Cùng máy | Cùng máy hoặc từ xa |
| Số client | Một client cho mỗi tiến trình | Nhiều client dùng chung |
| Xác thực | Lấy từ biến môi trường của tiến trình | Cần xác thực trên HTTP (OAuth hoặc token) |
| Lưu ý | stdout dành cho giao thức, log phải ghi ra stderr hoặc file | Kiểm tra header `Origin`, chạy local thì bind `127.0.0.1` |

Đổi transport: đặt `TRACKER_TRANSPORT=streamable-http` (mặc định `stdio`).

## Khi nào dùng Streamable HTTP

Câu hỏi để chọn: **server có cần sống độc lập với client không?** Nếu có, dùng Streamable HTTP.

| Tình huống | Chọn | Vì sao |
|---|---|---|
| Cả nhóm QA tra cứu chung một issue tracker | Streamable HTTP | Một server, mọi người thấy cùng dữ liệu, sửa lỗi và nâng cấp một chỗ |
| Server bọc API nội bộ, giữ secret của hệ thống phía sau | Streamable HTTP | Secret nằm trên máy chủ, không phải phát cho từng máy người dùng |
| Cung cấp cho ứng dụng web hoặc agent chạy trên cloud | Streamable HTTP | Client không chạy được tiến trình con trên máy chứa server |
| Cần phân quyền và audit theo từng người | Streamable HTTP + OAuth | Mỗi request mang danh tính riêng |
| Công cụ đọc file, chạy lệnh git trên máy mình | stdio | Cần đúng file trên máy đó, không phải mở cổng mạng |
| Một người dùng thử server đang viết | stdio | Không phải vận hành server hay làm xác thực |

Cái giá phải trả khi dùng HTTP: phải triển khai và giữ server chạy, làm xác thực, dùng HTTPS khi đi qua mạng, giới hạn tần suất, và tách dữ liệu giữa các người dùng.

### Cách nó hoạt động

- Server có một endpoint (ở đây là `/mcp`). Client gửi mỗi thông điệp bằng `POST`.
- Server trả lời bằng JSON, hoặc mở luồng SSE khi cần gửi thêm tiến độ, thông báo trước kết quả.
- Server có thể cấp header `Mcp-Session-Id` để giữ phiên. Session id không phải là xác thực.
- Transport này thay cho kiểu HTTP+SSE hai endpoint của bản đặc tả 2024-11-05.

### Đã thử trên server này

`client_demo.py` chạy đủ tool, resource, prompt qua `http://127.0.0.1:8000/mcp`. Gửi `initialize` tới server:

| Header `Origin` | Kết quả |
|---|---|
| Không có | 200, có session id |
| `http://127.0.0.1:8000` | 200, có session id |
| `http://evil.example` | 403 |

Chặn `Origin` lạ giúp chống trang web trong trình duyệt gọi trộm server local (DNS rebinding). Nó không thay cho xác thực: chương trình không phải trình duyệt có thể không gửi `Origin`.

## Giới hạn

Bản HTTP ở đây chỉ để học: bind `127.0.0.1`, chưa có xác thực, và `TRACKER_SCOPES` áp dụng chung cho mọi client. Không mở ra mạng khi chưa thêm xác thực. Dữ liệu issue là dữ liệu mẫu trong bộ nhớ.
