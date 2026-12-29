# Runbook: trợ lý release notes

**Người phụ trách:** [@thuytrangnt-2012](https://github.com/thuytrangnt-2012).
**Kênh góp ý:** link ở cuối mỗi bản nháp, mở một [GitHub issue](https://github.com/thuytrangnt-2012/century/issues)
kèm run id.

## Theo dõi

Mỗi lần chạy ghi một dòng vào `logs/metrics.jsonl`: thời gian, bản cấu hình, model, số commit, trạng thái, số
lần thử, lỗi bị loại, độ trễ, chi phí.

```powershell
python release_notes.py status
```

Người phụ trách chạy lệnh này **sau mỗi bản phát hành** và sau mỗi lần đổi bản cấu hình. Mã thoát 1 nghĩa là có
cảnh báo, nên có thể gắn vào lịch chạy tự động. Hiện chưa gắn: không có cảnh báo đẩy về máy.

Ngưỡng ([config/slo.json](config/slo.json), tính trên 10 lần chạy gần nhất của bản đang dùng):

| Chỉ số | Ngưỡng | Khi vượt |
|---|---|---|
| p95 độ trễ | 60s | Xem `reason` trong metrics. Nếu do timeout lặp lại: bật kill switch, chờ rồi thử lại |
| Chi phí trung bình mỗi lần | 0,10 USD (ước tính do CLI báo) | Xem số commit đầu vào và số lần thử |
| Tỷ lệ rơi về mẫu không dùng model | 20% | Xem `errors`, rollback nếu bắt đầu từ lúc đổi bản |
| Tỷ lệ bản nháp đầu bị loại | 20% | Như trên |
| Lần chạy bị chấm xấu | 0 | Đọc ghi chú, sửa, rồi đánh dấu `resolved` |

## Rollback

```powershell
python release_notes.py rollback
```

Trở về bản cấu hình ngay trước đó. Chỉ lùi được **một bậc**; muốn lùi tiếp thì `promote v1` (vẫn phải qua cổng
đánh giá). Lịch sử đổi bản nằm trong `logs/events.jsonl`.

Rollback chỉ đổi cấu hình (model, prompt, effort, timeout). Nếu lỗi nằm ở code thì quay lại commit trước trên
GitHub.

## Kill switch

```powershell
python release_notes.py kill
python release_notes.py resume
```

Khi bật, không có lệnh gọi model nào; công cụ vẫn ra bản nháp từ tiêu đề commit. Biến môi trường
`RELEASE_NOTES_KILL=1` có tác dụng tương tự.

## Đổi bản cấu hình hoặc model

1. Tạo `config/vN.json` với **tên model đầy đủ**, không dùng bí danh.
2. `python release_notes.py eval vN`
3. `python release_notes.py promote vN` (bị từ chối nếu chưa đạt hết, hoặc cấu hình bị sửa sau khi đánh giá)
4. Chạy thử một đầu vào, rồi `status`.

`--force` bỏ qua cổng và được ghi lại trong `logs/events.jsonl`. Chỉ dùng cho diễn tập.

## Khi có người báo bản nháp sai

1. `python release_notes.py feedback <run id> bad "mô tả"`
2. Thêm một ca vào `eval_cases.py` tái hiện lỗi.
3. Sửa prompt (bản mới) hoặc code, chạy lại `eval`.
4. `python release_notes.py feedback <run id> resolved "đã làm gì"`
