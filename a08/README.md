# A08: trace và phân loại lỗi

Agent được theo dõi là QA agent của A01 (5 test Playwright, 4 test hỏng).

## Trace

Mỗi lần chạy có một trace ID và một file `trace-<tên>-<id>.jsonl`, mỗi dòng một sự kiện:

| `kind` | Ghi gì |
|---|---|
| `start` | model, giới hạn lượt, token, thời gian |
| `model` | độ trễ, token (vào, ra, cache), `stop_reason` hoặc tên lỗi |
| `tool` | tên, tham số, độ trễ, thành công hay lỗi |
| `stop` | lý do dừng, số lượt, tổng token, kết luận, test chưa có kết luận |

## Các lần chạy (model thật)

Bảng đầy đủ: [runs.md](runs.md). Sáu lần: hai lần bình thường, một lần dùng model nhỏ, ba lần **cố ý đặt giới hạn thấp** (lượt, token, thời gian) để xem agent hỏng thế nào.

## Phân loại lỗi

Bảng: [failures.md](failures.md). Lỗi được phân loại bằng code, chỉ từ trace ([tracing.py](tracing.py)).

| Loại lỗi | Điều rút ra |
|---|---|
| `wrong_verdict` | `claude-haiku-5-5` sai 2/4 test, dù lý do dừng vẫn là `completed` |
| `verdict_without_evidence` | Cùng lần đó, nó kết luận cả 4 test mà không mở bằng chứng nào |
| `budget_overrun` | Giới hạn 3.000 token nhưng dùng 10.903: giới hạn chỉ được kiểm tra giữa hai lượt gọi |
| `model_timeout`, `stopped_api_error` | Hết giờ nhưng agent ghi lý do dừng là `api_error`, dễ hiểu nhầm là lỗi phía API |
| `stopped_max_turns` | Dừng khi còn 2 test chưa có kết luận |

## Mỗi loại lỗi là một ca đánh giá

[evals.py](evals.py) dựng lại từng loại lỗi bằng model kịch bản rồi kiểm tra code phát hiện và xử lý đúng. Kết quả: [evals.log](evals.log), 14/14. `run.py report` báo nếu có loại lỗi nào chưa có ca (hiện không có).

## Ảnh kết quả

Các lần chạy:

![runs](evidence-1-runs.png)

Phân loại lỗi:

![failures](evidence-2-failures.png)

Ca đánh giá:

![evals](evidence-3-evals.png)

## Chạy

Cần thư mục `a01` nằm cạnh `a08`, Playwright và CLI đã đăng nhập.

```powershell
python evals.py          # không cần model, không cần trình duyệt
python run.py            # chạy thật, ghi trace mới
python run.py report     # dựng lại hai bảng từ trace đã lưu
```

## Giới hạn

- Sáu lần chạy, mỗi cấu hình một lần: chỉ cho thấy lỗi có thể xảy ra, không cho biết tần suất. Không đo pass^k ở bài này.
- Ca đánh giá kiểm tra code (phát hiện, dừng, không bịa kết luận). Chúng không chứng minh model sẽ không kết luận sai nữa; muốn biết phải chạy lại model thật.
- Chưa sửa hai điểm yếu tìm được (vượt ngân sách token, lý do dừng khi hết giờ) trong agent A01.
- Token gồm cả đọc và ghi cache. Độ trễ model gồm thời gian khởi động CLI.
