# A07: subagents

Bốn test hỏng, mỗi test một log 150 dòng. Agent chính không đọc log, chỉ giao việc.

## Các subagent ([agents.json](agents.json))

| Agent | Việc | Tool | Output |
|---|---|---|---|
| `main` | chia việc, trả lời người dùng | `delegate`, `finish` | tóm tắt |
| `log_reader` | tìm nguyên nhân từ log của **đúng một** test | `search_log`, `read_lines`, `submit_result` | `cause` (danh sách cố định), `line`, `quote`, `explanation`, `confidence` |
| `reporter` | gộp kết quả theo nguyên nhân chung, chọn việc làm trước | `submit_report` | `groups`, `first_action` |

Mỗi subagent có hội thoại riêng, bắt đầu từ một câu giao việc. `log_reader` không biết log của test khác.

Code kiểm tra output: tool ngoài danh sách bị từ chối, giá trị ngoài định dạng bị từ chối, `quote` phải nằm đúng ở dòng `line`, báo cáo phải nêu mỗi test đúng một lần.

## Song song hay tuần tự

- Bốn `log_reader` **độc lập** (khác log, chỉ đọc) nên chạy song song.
- `reporter` **phụ thuộc** cả bốn kết quả nên chạy sau. Nếu agent chính giao sớm, code từ chối.

## Log một lần giao việc (model thật `claude-sonnet-5-6`)

Đầy đủ ở [delegation.log](delegation.log), kết quả ở [result.json](result.json). Trích:

```
   3.5s [main] DELEGATE 4 independent log_reader jobs in parallel: test_checkout, test_orders, test_login, test_total
   3.5s [log_reader test_checkout] START with its own context: 'Test test_checkout failed. Its log has 150 lines. Find the cause.'
  13.5s [log_reader test_checkout] RETURN {"test": "test_checkout", "cause": "api_error", "line": 98, ...}
  17.1s [main] DELEGATE reporter (depends on all log_reader results, so it runs after them)
  17.1s [reporter] START with the 4 results only (2037 chars, no logs)
```

- Đúng 4/4 nguyên nhân.
- Bốn log dài 32.294 ký tự; ngữ cảnh lớn nhất của agent chính là 4.408 ký tự.
- `reporter` nhận ra `test_checkout` và `test_orders` cùng do hết kết nối database.

## Ảnh kết quả

Giao việc, bốn agent chạy song song:

![delegation](evidence-1-delegation.png)

Gộp kết quả và trả lời:

![return](evidence-2-return.png)

Kiểm tra offline (13/13, dòng tổng ở [test_run.log](test_run.log)):

![tests](evidence-3-tests.png)

## Chạy

Cần thư mục `a01` nằm cạnh `a07`.

```powershell
python test_subagents.py     # 13 kiểm tra, không cần model
python subagents.py
```

## Giới hạn

- Log là dữ liệu tự tạo, dòng lỗi khá rõ, nên 4/4 không nói nhiều về log thật.
- Không đo so sánh với một agent đọc cả bốn log, cũng không đo thời gian chạy tuần tự.
- Tổng token của năm subagent cộng agent chính không được đo. Ngữ cảnh chính nhỏ không có nghĩa là rẻ hơn.
- `log_reader` của `test_total` ghi chú rằng log không chứa tên test: nó tin vào việc được giao đúng log.
