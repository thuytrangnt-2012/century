# H02: harness tìm, chọn và nạp skill thế nào

Skill dùng để thử: [review-code-checklist](skill/review-code-checklist/SKILL.md). Log: [trace.log](trace.log),
dữ liệu từng bước và câu trả lời cuối: [results.json](results.json), kịch bản: [probe.py](probe.py).

Mỗi ca là một lần chạy thật bằng harness CLI có sẵn trong một thư mục tạm. Ba câu hỏi "tìm thấy, được chọn,
được nạp" được trả lời **từ luồng sự kiện**, không hỏi model:

| Câu hỏi | Nhìn vào đâu trong log | Ai làm |
|---|---|---|
| Tìm thấy? | sự kiện khởi động liệt kê tên skill | harness quét thư mục |
| Được chọn? | có tool call `Skill` với đúng tên | **model đề xuất**, dựa trên `description` |
| Được nạp? | nội dung `SKILL.md` xuất hiện trong ngữ cảnh | harness đọc file và đưa vào |

## 3 mức nạp

| Mức | Nạp gì | Khi nào | Đo được ở ca S1 |
|---|---|---|---|
| 1 | tên và `description` | luôn luôn, lúc khởi động | +78 token (8853 khi không có skill, 8931 khi có) |
| 2 | thân `SKILL.md` | khi model chọn skill | lần gọi sau: 9175 (+244) |
| 3 | file phụ, ví dụ `references/checklist.md` | khi hướng dẫn trong skill cần đến | lần gọi sau nữa: 9386 (+211) |

Số ở mức 2 và 3 gồm cả lượt tool call và kết quả, không chỉ nội dung file. Skill thử rất nhỏ; skill lớn thì
chênh lệch giữa mức 1 và mức 2 mới đáng kể, đó là lý do chia mức.

## Kết quả: 7/7 đúng mong đợi

| Ca | Thiết lập | Tìm thấy | Được chọn | Được nạp | File phụ |
|---|---|---|---|---|---|
| S0 | không có skill | không | không | không | không |
| S1 | skill đúng, yêu cầu khớp | có | có | có | có |
| S2 | skill đúng, câu hỏi không liên quan | có | **không** (đúng) | không | không |
| F1 | đặt ở `skills/` thay vì `.claude/skills/` | **không** | không | không | không |
| F2 | `description` chỉ ghi "Internal helper notes." | có | **không** | không | không |
| F3 | xoá `references/checklist.md` | có | có | có | **lỗi đọc file** |
| F4 | luật quyền cấm skill | có | có | **không** | không |

## Skill chạy sai thì lần theo thứ tự này

1. **Không có trong danh sách khởi động** → sai thư mục hoặc tên file (F1).
2. **Có trong danh sách nhưng không có tool call `Skill`** → `description` không nói rõ khi nào dùng (F2).
3. **Có tool call nhưng trả lỗi** → quyền hoặc harness chặn (F4).
4. **Nạp được nhưng một bước sau lỗi** → thiếu file phụ hoặc thiếu tool (F3).

Ở F1 và F2 lần chạy vẫn kết thúc `success` và vẫn trả lời review bình thường: **nhìn câu trả lời không biết
skill đã không chạy**, phải xem log. Ở F3 và F4 model có nói trong câu trả lời là không dùng được checklist hoặc
skill, nhưng trạng thái kết thúc vẫn là `success`.

## Giới hạn

- Mỗi ca chạy một lần, một model (`claude-sonnet-5-6`), một skill nhỏ. Việc chọn skill do model nên có thể khác
  giữa các lần chạy.
- Chưa thử nhiều skill có mô tả chồng nhau, và skill có script cần quyền chạy lệnh.

## Chạy lại

```powershell
python probe.py          # cả 7 ca
python probe.py S1 --raw # xem sự kiện thô của một ca
```
