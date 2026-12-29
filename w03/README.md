# W03: trợ lý viết release notes

Đầu vào là danh sách commit, đầu ra là bản nháp release notes tiếng Việt cho người dùng, mỗi dòng dẫn commit gốc.
Đây là công cụ dòng lệnh chạy từ repo này, **không có địa chỉ web** (chạy model cần phiên đăng nhập CLI).

```
commit ─> bỏ cặp revert, che bí mật ─> model (ghim bản) ─> code kiểm ─> bản nháp ─> người duyệt
                                              ▲                │
                                              └── thử lại 1 lần┘── vẫn sai / timeout / kill switch ─> mẫu không dùng model
```

## Chạy

```powershell
python release_notes.py fetch conventional-changelog/commitlint 25
python release_notes.py run inputs/commitlint.json
python release_notes.py status
python release_notes.py rollback
```

## Yêu cầu và nơi đáp ứng

| Yêu cầu | Ở đâu |
|---|---|
| Người phụ trách, theo dõi, rollback, kill switch | [RUNBOOK.md](RUNBOOK.md) |
| SLO độ trễ và chi phí | [config/slo.json](config/slo.json) |
| Ghim phiên bản model | `claude-sonnet-5-6` trong [config/v2.json](config/v2.json); câu trả lời từ model khác bị bỏ |
| Kênh góp ý | link trong mỗi bản nháp (GitHub issue) và lệnh `feedback` |
| Bộ đánh giá, cổng trước khi đổi bản | [eval_cases.py](eval_cases.py), [eval/](eval) |
| Rà soát bảo mật | [SECURITY.md](SECURITY.md) |

## Kết quả chạy thật (2026-12-29)

**Đánh giá** (một lần thử mỗi ca, không thử lại):

| Bản | Nội dung | Kết quả |
|---|---|---|
| v1 | prompt ngắn, một câu | 8/8 |
| v2 (đang dùng) | prompt có luật rõ | 8/8 |
| v3 | **cố ý làm hỏng** để diễn tập: dẫn commit theo số thứ tự | 1/8 |

Bộ đánh giá **không phân biệt được v1 và v2**: ca hiện có chưa đủ khó. Chọn v2 vì luật được viết ra, không phải
vì điểm cao hơn. Lần đánh giá v2 đầu tiên được 6/7 do một lệnh gọi treo quá 90s
([eval/v2-run1.log](eval/v2-run1.log)); chạy lại đạt đủ.

**Dữ liệu thật** (25 commit của `conventional-changelog/commitlint`, repo công khai, [live.log](live.log)):

- Bản nháp đầu đưa một tính năng **đã bị revert** vào mục "Tính năng mới"
  ([notes/commitlint-26467252.md](notes/commitlint-26467252.md)). Đã ghi góp ý `bad`, `status` báo động.
- Sửa bằng code (cặp commit và revert triệt tiêu nhau), thêm ca E8, chạy lại: mục đó biến mất
  ([notes/commitlint-30c2b450.md](notes/commitlint-30c2b450.md)).

**Diễn tập rollback:**

- Lần 1 ([drill-run1.log](drill-run1.log)): ép v3 hỏng lên. Lần thử lại cứu được mọi bản nháp nên `status` vẫn
  báo xanh. Đây là lỗ hổng giám sát.
- Thêm chỉ số "tỷ lệ bản nháp đầu bị loại", diễn tập lại ([drill.log](drill.log)):

```
ALERT first draft rejected: 100% (limit 20%)
> python release_notes.py rollback
rollback: current=v2 previous=None (was v3)
```

Kill switch được thử trong [drill-run1.log](drill-run1.log): lần chạy ra trạng thái `killed`, 0 USD.

**Kiểm offline** bằng model giả: [test_release_notes.py](test_release_notes.py), 29/29 ([checks.log](checks.log)).

## Giới hạn

- Mới chạy trên 2 đầu vào và 8 ca tự viết; chưa có người dùng thật nào góp ý. Góp ý `bad` ở trên là từ bước
  duyệt bản nháp.
- Code chỉ kiểm được id, loại commit, link và bí mật, **không kiểm câu chữ có đúng với commit không**.
- Commit không theo chuẩn `feat:`/`fix:` thì không kiểm được độ phủ.
- `status` phải chạy tay; issue trên GitHub không tự chảy vào số đo.
- Chi phí là ước tính do CLI báo, không phải hoá đơn.
