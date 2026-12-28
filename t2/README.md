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
| Host | Ứng dụng người dùng mở, chứa model, quyết định nối server nào và có cho gọi tool hay không | Claude Code, Claude Desktop |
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

Chọn stdio khi server là công cụ cá nhân trên máy mình. Chọn Streamable HTTP khi nhiều người hoặc nhiều ứng dụng dùng chung một server.

Đổi transport: đặt `TRACKER_TRANSPORT=streamable-http` (mặc định `stdio`).

## Giới hạn

Bản HTTP ở đây chỉ để học: bind `127.0.0.1`, chưa có xác thực, và `TRACKER_SCOPES` áp dụng chung cho mọi client. Không mở ra mạng khi chưa thêm xác thực. Dữ liệu issue là dữ liệu mẫu trong bộ nhớ.
