# A02: lập kế hoạch và giữ trạng thái khi refactor nhiều file

Agent nhận một mục tiêu refactor (`task.json`), lập kế hoạch một lần, rồi làm từng bước. Mục tiêu, kế hoạch và tiến độ nằm trong file, nên dừng giữa chừng vẫn làm tiếp được.

## File cần xem

| File | Nội dung |
|---|---|
| [plan.md](plan.md) | kế hoạch và tiến độ (bản cho người đọc) |
| [state.json](state.json) | checkpoint: mục tiêu, từng bước, hash file trước và sau |
| [run.log](run.log) | lần chạy thật: dừng sau 2 bước rồi chạy tiếp |
| [test_run.log](test_run.log) | 15 kiểm tra offline bằng model giả |

`plan.md`, `state.json`, `run.log` là bản chép từ thư mục `run/` sau lần chạy thật.

## Chạy

```powershell
python test_refactor.py              # không cần đăng nhập
python refactor.py --stop-after 2    # model thật qua CLI đã đăng nhập, dừng giữa chừng
python refactor.py                   # chạy tiếp từ checkpoint
python refactor.py --reset           # làm lại từ đầu
```

## Cách giữ trạng thái

1. Lập kế hoạch một lần: mỗi bước một file, chỉ trong `shop/`. Khi chạy tiếp không lập lại.
2. Mỗi bước gửi cho model mục tiêu, toàn bộ kế hoạch, ghi chú của các bước đã xong và file đang sửa.
3. Ghi checkpoint `writing` (hash trước và sau) **trước** khi sửa file, ghi file, rồi đánh dấu `done`. File được ghi nguyên khối (file tạm rồi đổi tên).
4. Khi chạy tiếp, đối chiếu checkpoint với file thật:
   - bước `writing` mà file đã là bản mới: đánh dấu xong;
   - file còn là bản cũ: làm lại bước đó;
   - file khác cả hai, hoặc file đã xong bị sửa tay: dừng `conflict`, không ghi đè.
5. Xong hết mới kiểm: không còn `calc`, `1.1`, `USD` ngoài chỗ cho phép, và test hành vi trong `test_shop.py` phải pass.

Agent sửa bản chép trong `run/work/`; `sample/` giữ nguyên.

## Stop reason

`completed`, `paused`, `interrupted`, `conflict`, `goal_changed`, `invalid_plan`, `bad_step` (mã không biên dịch 2 lần), `token_budget`, `llm_error`, `verify_failed`.

## Kết quả lần chạy thật

6 bước. Dừng sau bước 2 (`paused`, 7.109 token), chạy lại làm tiếp bước 3 đến 6 rồi `completed` (tổng 16.508 token), 4/4 test hành vi pass.

## Ảnh kết quả

Dừng giữa chừng rồi chạy tiếp:

![resume](evidence-1-resume.png)

Kế hoạch và tiến độ lưu ra file:

![plan](evidence-2-plan.png)

Test tiến trình bị kill, file bị sửa tay (model giả):

![tests](evidence-3-tests.png)

## Giới hạn

- Bài mẫu nhỏ (6 file Python), mới chạy thật một lần.
- Dừng giữa chừng trong lần chạy thật là dừng chủ động bằng `--stop-after`. Trường hợp tiến trình chết giữa lúc ghi file được kiểm trong test offline bằng model giả.
- Test chạy mã do model viết ngay trên máy, không có sandbox; chỉ nên dùng với mã mẫu.
- Kiểm tra cuối fail thì agent chỉ báo, không tự sửa lại.
