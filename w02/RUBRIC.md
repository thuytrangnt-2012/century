# Rubric chấm kết quả đã gộp

Người chấm đọc lại đoạn code và tự kiểm từng phát hiện, không tin lời nhánh review.

## Ba tiêu chí cho mỗi phát hiện

| Tiêu chí | 2 | 1 | 0 |
|---|---|---|---|
| `correct` (đúng với code) | Lỗi có thật, chỉ ra được từ chính đoạn code và test đã cho | Phụ thuộc giả định về phần code không nhìn thấy | Sai, hoặc chỉ là sở thích viết code |
| `trigger` (tái hiện được) | Có input cụ thể, chạy với input đó sẽ thấy lỗi | Mô tả tình huống nhưng chưa thành input cụ thể | Không có input, hoặc input đó không gây lỗi |
| `fix` (cách sửa) | Sửa đúng lỗi và không làm hỏng hành vi đang có | Đúng hướng nhưng còn thiếu | Không sửa được lỗi hoặc gây lỗi mới |

Với lỗi "thiếu test", `trigger` là input mà bộ test hiện tại chưa chạy tới.

## Đối chiếu giữa hai nhánh

`duplicate_of`: nếu phát hiện này nói về **cùng một lỗi gốc** với một phát hiện khác (dù khác dòng, khác cách
diễn đạt, khác mức nghiêm trọng), ghi id của phát hiện kia. Cùng một dòng nhưng là hai lỗi khác nhau thì
không phải trùng. Không trùng thì để chuỗi rỗng.

## Quy tắc ra kết luận (code thực hiện, không phải model)

- Một lỗi là **confirmed** khi `correct = 2` và `trigger >= 1`; **rejected** khi `correct = 0`; còn lại là **disputed**.
- Xét theo thứ tự, gặp dòng nào đúng trước thì dùng dòng đó:

| Điều kiện | Kết luận |
|---|---|
| Có lỗi confirmed mức `high` | `block` |
| Một nhánh hoặc bước chấm bị timeout, lỗi, hay chấm thiếu id | `incomplete` (không bao giờ `approve`) |
| Có lỗi disputed mức `high` | `needs_human` |
| Có lỗi confirmed mức `medium` | `changes_requested` |
| Còn lại | `approve` |
