# M01: ba phiên agent chạy song song

Việc chung: một API đặt hàng nhỏ ([shop_api.py](shop_api.py)). Ba phiên làm test, tài liệu và review cùng lúc.

## Tách biệt

| Phiên | Branch | File duy nhất được ghi |
|---|---|---|
| `tests` | `m01-tests` | `test_shop_api.py` |
| `docs` | `m01-docs` | `API.md` |
| `review` | `m01-review` | `REVIEW.md` |

- Mỗi phiên có hội thoại riêng và bản sao code riêng (`sessions/<tên>/`).
- Code chặn việc ghi file khác, kể cả `shop_api.py` ([sessions.py](sessions.py)).
- Trước khi gộp, code kiểm tra không file nào bị hai phiên cùng đổi; nếu có thì dừng.
- Phiên `tests` chạy code do model viết trên máy, nên test chỉ được import `unittest` và `shop_api`.

[test_isolation.py](test_isolation.py) kiểm tra các điểm trên bằng model kịch bản: 9/9 ([isolation-tests.log](isolation-tests.log)).

## Kết quả chạy thật (`claude-sonnet-5-6`)

Log: [run.log](run.log). Cả ba bắt đầu ở giây 0 và xong ở giây 23,6 đến 24,6.

## Sau khi gộp

- Gộp không xung đột: mỗi phiên chỉ thêm một file.
- 21 test trên bản gộp: **14 đạt, 7 không đạt** ([merged-tests.log](merged-tests.log)). Bảy test không đạt là lỗi thật trong `shop_api.py`; không sửa code và không nới test.
- [REVIEW.md](REVIEW.md) nêu 7 vấn đề. Các test không đạt nằm trong mục 1 đến 4; mục 5 đến 7 chỉ review nêu ra.
- [API.md](API.md) mô tả đúng hành vi hiện tại, kể cả hành vi lỗi. Ví dụ trong tài liệu chưa được chạy thử.

## Giới hạn

- Máy chạy không có `git`: phiên làm việc trong thư mục riêng, branch được tạo và gộp trên web GitHub sau khi chạy. Không dùng `git worktree`.
- Mỗi phiên chỉ sở hữu một file mới nên khó xung đột. Bài này chưa thử trường hợp hai việc cần sửa cùng một file.
- Không đo token và không so với một phiên làm lần lượt cả ba việc.

## Ảnh kết quả

Ba phiên chạy song song:

![parallel](evidence-1-parallel.png)

Test trên bản gộp:

![merged](evidence-2-merged-tests.png)

Kiểm tra tách biệt:

![isolation](evidence-3-isolation.png)

## Chạy

Cần thư mục `a01` nằm cạnh `m01`, CLI đã đăng nhập.

```powershell
python test_isolation.py   # không cần model
python sessions.py
python -m unittest test_shop_api   # sau khi gộp
```
