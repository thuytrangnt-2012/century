# R02: đánh giá truy hồi và độ bám nguồn

Đánh giá pipeline [R01](../r01/README.md). Truy hồi và câu trả lời được chấm **riêng**, để biết lỗi nằm ở đâu.

- **Bộ câu hỏi có nhãn** (viết trước khi chạy): [questions.py](questions.py): 16 câu có đáp án (9 dùng đúng từ
  trong tài liệu, 7 diễn đạt lại), 6 câu không có đáp án, 6 câu đối chứng cho người chấm
- **Bảng điểm:** [SCORES.md](SCORES.md), chi tiết từng câu: [results.json](results.json)
- Code: [evaluate.py](evaluate.py); kiểm cách tính điểm 8/8: [test_evaluate.py](test_evaluate.py), [checks.log](checks.log)

## Kết quả (`claude-sonnet-5-6`, top-4, chạy một lần)

| Truy hồi | recall@1 | recall@2 | recall@4 | MRR@4 |
|---|---|---|---|---|
| tất cả 16 câu | 62% | 88% | 88% | 0,75 |
| dùng đúng từ trong tài liệu | 89% | 100% | 100% | 0,94 |
| diễn đạt lại | 29% | 71% | 71% | 0,50 |

| Câu trả lời | Kết quả |
|---|---|
| Độ bám nguồn (câu được đoạn nó trích dẫn chứng minh) | 37/37 |
| Câu có đáp án nhưng trả "không tìm thấy" | 2/16 (Q10, Q13) |
| Câu không có đáp án, trả đúng "không tìm thấy" | 5/6 |
| Người chấm làm đúng trên câu đối chứng | 6/6 |

## Đọc kết quả

- **Điểm yếu là truy hồi.** Hỏi bằng từ khác tài liệu thì recall@4 tụt từ 100% xuống 71%. Đây là giới hạn của
  tìm theo từ khoá; bước tiếp theo hợp lý là thêm embedding rồi đo lại bằng chính bộ này.
- **Truy hồi trượt thì hệ thống từ chối, không bịa.** Hai câu trả "không tìm thấy" (Q10, Q13) đúng là hai câu
  không lấy được đoạn cần.
- **Ca U04 trượt:** hỏi có viết được tiếng Nhật không, hệ thống trả `answered` với câu "công cụ tạo bản nháp bằng
  tiếng Việt; đoạn này không cho biết có viết được tiếng Nhật không". Nội dung không bịa, nhưng đáng ra phải là
  "không tìm thấy". Cờ `found` chưa phân biệt "có thông tin liên quan" với "trả lời được câu hỏi". Tôi giữ
  nguyên kết quả, không sửa prompt sau khi đã thấy đề.

## Độ bám nguồn được chấm thế nào

Một lần gọi model riêng nhận từng câu trả lời **cùng đúng các đoạn câu đó trích**, không thấy các đoạn khác. Câu
chỉ được tính là bám nguồn khi đoạn đó nói hoặc suy ra trực tiếp được cả câu. Trước khi tin, người chấm được thử
trên 6 câu biết trước đáp án (3 đúng, 3 thêm thắt hoặc nói quá).

## Giới hạn

- Người chấm cùng model với bên trả lời; 37/37 nên đọc là "không phát hiện lỗi", không phải "không có lỗi". 6 câu
  đối chứng khá dễ.
- Chưa đo **độ đúng và đủ** của câu trả lời so với đáp án mẫu; bám nguồn không có nghĩa là trả lời đủ.
- Bộ câu hỏi do cùng người viết pipeline và tài liệu, cỡ nhỏ.

## Chạy

```powershell
python evaluate.py retrieval   # chỉ recall@k, không cần model
python evaluate.py             # toàn bộ
python test_evaluate.py
```
