# A01: vòng lặp agent phân tích lỗi test Playwright

Sau mỗi lần CI chạy E2E, agent đọc kết quả, lấy thêm bằng chứng hoặc chạy lại test, kết luận nguyên nhân cho từng test fail, rồi dừng.

## Chạy

```powershell
pip install playwright
python -m playwright install chromium
python test_agent.py                 # không cần đăng nhập hay API key
python agent.py                      # model thật, dùng gói thuê bao đã đăng nhập trong CLI
python agent.py --max-turns 2        # dừng đúng giới hạn lượt
```

Có hai cách gọi model. Mặc định (`cli_backend.py`) mỗi lượt là một lần gọi CLI không tương tác, tool sẵn có của CLI bị tắt, model chỉ đề nghị tool dưới dạng JSON còn `agent.py` tự chạy. `--backend api` gọi Messages API (cần `pip install anthropic` và `ANTHROPIC_API_KEY`). Đổi model bằng biến `AGENT_MODEL`.

Với cách mặc định, mỗi lượt gửi lại toàn bộ hội thoại, không đặt được trần token cho từng câu trả lời, và số token gồm cả phần phụ của CLI.

## Vòng lặp

```
quan sát (kết quả Playwright) -> model chọn tool -> chạy tool -> trả kết quả cho model -> kiểm điều kiện dừng -> lặp
```

| Tool | Việc |
|---|---|
| `get_failure_details` | lỗi, console, network, HTML lúc chạy gần nhất |
| `get_test_source` | mã nguồn test |
| `retry_test` | chạy lại một test, tối đa 2 lần mỗi test |
| `submit_verdict` | ghi nguyên nhân, bằng chứng, bước tiếp theo |

Không tool nào sửa mã hay dữ liệu. Nội dung từ app (lỗi, console, HTML) được coi là dữ liệu, không phải lệnh.

## Giới hạn và stop reason

Mặc định: 10 lượt gọi model, 80.000 token (vào + ra), 180 giây. Mỗi lần dừng đều ghi `stop_reason` và danh sách test chưa có kết luận.

| `stop_reason` | Khi nào |
|---|---|
| `completed` | mọi test fail đã có kết luận |
| `max_turns`, `token_budget`, `time_budget` | chạm giới hạn |
| `no_progress` | gọi cùng tool, cùng tham số quá 3 lần |
| `gave_up` | model kết thúc lượt 2 lần khi còn test chưa kết luận |
| `max_tokens`, `model_context_window_exceeded` | câu trả lời bị cắt, không chạy tool nào trong đó |
| `refusal` | model từ chối |
| `api_error` | gọi API lỗi sau khi SDK đã thử lại |
| `unexpected_stop_reason` | giá trị chưa xử lý |

`pause_turn` được gửi tiếp. Tool lỗi hoặc tham số sai được trả về với `is_error` để model tự sửa.

## Bộ test mẫu

`suite.py` là một trang shop nhỏ (HTML thuần, không phải React) và 5 test. Trang và API được giả lập bằng `page.route`, không mở cổng mạng. Lỗi được cài sẵn:

| Test | Lỗi cài sẵn | Kết luận mong đợi |
|---|---|---|
| `test_login` | nút đổi id | `locator_outdated` |
| `test_discount` | giảm giá áp hai lần | `app_bug` |
| `test_products` | API trả 500 | `api_error` |
| `test_stock` | request đầu timeout, lần sau chạy | `flaky` hoặc `network_timeout` |
| `test_title` | không lỗi | không cần kết luận |

## Kết quả chạy với model thật

| Lần chạy | Dừng | Lượt | Token | Giây | Log |
|---|---|---|---|---|---|
| bình thường | `completed`, 4/4 test fail có kết luận đúng như bảng trên | 3 | 16.967 | 22,4 | `run-completed.log`, `run-completed.json` |
| `--max-turns 2` | `max_turns`, còn `test_products` và `test_stock` chưa kết luận | 2 | 9.387 | 10,7 | `run-max_turns.log`, `run-max_turns.json` |

Đây là một lần chạy mỗi loại trên bộ test nhỏ, chưa đủ để nói về độ chính xác của agent.

## Ảnh kết quả

Chạy hoàn thành:

![completed](evidence-1-completed.png)

Dừng đúng giới hạn lượt:

![max_turns](evidence-2-max-turns.png)

Test các stop reason (model giả):

![stop reasons](evidence-3-stop-reasons.png)

## Giới hạn của bài

- `test_agent.py` dùng model giả theo kịch bản. Nó chứng minh giới hạn và stop reason, không chứng minh model phân tích đúng.
- Token được kiểm trước mỗi lượt, nên có thể vượt ngân sách tối đa bằng một lượt.
- Giới hạn thời gian được kiểm giữa các lượt; một tool đang chạy không bị ngắt giữa chừng (mỗi thao tác Playwright có timeout riêng).
