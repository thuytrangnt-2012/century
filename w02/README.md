# W02: review test và bảo mật song song, gộp có đối chiếu, chấm theo rubric

Đầu vào là một thay đổi code nhỏ kèm test. Đầu ra là một danh sách lỗi đã gộp và một kết luận
(`block`, `incomplete`, `needs_human`, `changes_requested`, `approve`).

```
                 ┌─> tests    (đúng/sai, độ phủ)   timeout 150s ─┐
code + test ─────┤                                               ├─> lọc trích dẫn ─> chấm theo rubric ─> gộp ─> kết luận
                 └─> security (bảo mật)            timeout 120s ─┘      (code)        (model, 180s)      (code)   (code)
```

- Workflow: [workflow.py](workflow.py)
- Rubric: [RUBRIC.md](RUBRIC.md) (cũng là prompt của bước chấm, nên tài liệu và code không lệch nhau)
- Kết quả đã gộp: [REPORT.md](REPORT.md), dữ liệu đầy đủ ở [results.json](results.json)

## Timeout riêng cho từng nhánh

Mỗi lệnh gọi có hạn riêng (`TIMEOUTS`), tính từ lúc nhánh đó bắt đầu. Quá hạn thì tiến trình bị dừng và
câu trả lời đến muộn bị bỏ. Thiếu một nhánh thì không bao giờ `approve`.

Log chạy thật khi **cố ý** hạ hạn của nhánh security xuống 2s ([timeout.log](timeout.log)):

```
[C6] tests: ok (timeout 150s) start +0.0s end +2.8s, 0 findings
[C6] security: timeout (timeout 2s) start +0.0s end +2.0s
[C6] merge: 0 findings -> 0 defects (0 duplicates joined), verdict incomplete
```

C6 là ca code đã ổn, bình thường ra `approve`. Ở đây nhánh còn lại không thấy lỗi nhưng kết luận vẫn là
`incomplete`.

## Bước gộp đối chiếu thế nào

1. **Code** bỏ phát hiện trích dẫn đoạn không có trong file.
2. **Người chấm** đọc lại code, chấm từng phát hiện theo `correct`, `trigger`, `fix`, và chỉ ra hai phát hiện
   nào là cùng một lỗi (`duplicate_of`). Phải chấm đủ mọi id, thiếu một id thì kết quả là `incomplete`.
3. **Code** nối các phát hiện trùng, ghi lại khi hai nhánh chấm mức nghiêm trọng khác nhau, lấy mức từ báo cáo
   được công nhận (báo cáo sai không đẩy mức lên được), rồi ra kết luận theo bảng trong rubric.

## Kết quả chạy thật (`claude-sonnet-5-6`, 6 ca, [cases.py](cases.py), [run.log](run.log))

Nhãn (lỗi cài sẵn và kết luận mong đợi) viết trước khi chạy.

| Ca | Nội dung | Kết luận | Lỗi cài sẵn tìm được | confirmed / disputed / rejected |
|---|---|---|---|---|
| C1 | SQL ghép chuỗi | `block` | 1/1 | 2 / 1 / 0 |
| C2 | phân trang lệch một trang | `block` | 1/1 | 2 / 1 / 0 |
| C3 | đọc file theo tên người dùng gửi | `block` | 1/1 | 3 / 0 / 0 |
| C4 | ghi mật khẩu ra log | `block` | 1/1 | 2 / 1 / 0 |
| C5 | eval và danh sách rỗng | `block` | 2/2 | 3 / 0 / 0 |
| C6 | đối chứng: code đã ổn | `approve` | không cài lỗi | 0 / 0 / 0 |

- Kết luận khớp nhãn: 6/6.
- Người chấm không xác nhận hết: 3 trong 15 phát hiện bị hạ xuống `disputed`, ví dụ ở C1 nhánh tests báo `high`
  cho `TypeError` khi truyền số, người chấm cho rằng còn tùy nơi gọi và đây là lỗi khác với SQL injection cùng dòng.
- Song song: tổng thời gian hai nhánh cộng lại khoảng 58s, thời gian chờ thực khoảng 34s. Bước chấm thêm khoảng 40s.

## Kiểm offline ([test_workflow.py](test_workflow.py), 22/22, [checks.log](checks.log))

Dùng model giả để tạo các tình huống lần chạy thật không gặp: hai nhánh chạy đồng thời; nhánh chậm bị cắt
đúng hạn của nó trong khi nhánh kia vẫn được tính; nhánh ném lỗi; trích dẫn bịa bị loại; **hai nhánh báo cùng
một lỗi được nối lại**; người chấm bác phát hiện; người chấm thiếu id hoặc bị timeout.

## Giới hạn

- 6 ca tự viết, lỗi cài sẵn khá rõ, chạy một lần. Chưa nói được gì về code thật lớn hơn.
- Lần chạy thật **không có** cặp phát hiện nào được nối (hai nhánh được dặn không lấn sân nhau) và không có trích
  dẫn bịa. Hai phần này mới chỉ được chứng minh bằng model giả.
- Người chấm cùng model với hai nhánh review, nên không phải kiểm chứng độc lập. Không có phát hiện nào bị
  `rejected`, chưa đo được người chấm bắt lỗi sai tốt đến đâu.
- "Lỗi cài sẵn tìm được" đối chiếu theo dòng, không theo nội dung.

## Chạy

```powershell
python test_workflow.py               # offline, không cần model
python workflow.py                    # 6 ca với model thật qua CLI đã đăng nhập
python workflow.py --demo-timeout     # cố ý làm nhánh security quá hạn
```
