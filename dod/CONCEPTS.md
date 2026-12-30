# DoD G8, G9: Harness và RAG (bản nháp để đọc và viết lại bằng lời của mình)

## G8 Harness: khi nào cần harness, khi nào đóng gói skill để chạy trong nó

- **Chỉ cần gọi model một lần** (phân loại, tóm tắt, sinh bản nháp như [W03](../w03/README.md)): không cần vòng
  lặp agent; code gọi model, kiểm đầu ra, dừng.
- **Cần harness** khi model phải tự chọn bước tiếp theo, đọc hoặc ghi file, chạy lệnh: lúc đó cần thứ thực thi
  tool, giữ quyền, giới hạn và ghi vết ([H01](../h01/README.md)).
- **Đóng gói thành skill** khi một quy trình lặp lại, chỉ cần đôi lúc, và dài hơn mức nên để thường trực trong
  system prompt: harness chỉ nạp tên và mô tả, khi cần mới nạp thân ([H02](../h02/README.md)).
- **Không đóng gói thành skill** luật bắt buộc lần nào cũng phải giữ: model có thể không chọn skill (ca F2). Luật
  đó đặt ở quyền, hook hoặc code.

## AG 18: tự viết vòng lặp hay dùng framework có sẵn

| Nhu cầu | Vòng lặp tự viết ([A01](../a01)) | Harness có sẵn (Claude Agent SDK) | LangGraph |
|---|---|---|---|
| Lưu trạng thái để chạy tiếp | tự làm ([A02](../a02), checkpoint ra file) | có session, resume | có checkpointer |
| Phê duyệt của người | tự làm | quyền `ask`, hook, callback | ngắt đồ thị để chờ duyệt |
| Trace | tự ghi ([A08](../a08)) | luồng sự kiện, hook | cần cấu hình thêm công cụ theo dõi |
| Sandbox | tự lo | có luật quyền; cô lập tiến trình vẫn là việc của mình | tự lo |

**Chọn cho dự án này:** vòng tự viết cho bài A01 đến A08 vì mục đích là thấy từng stop reason và giới hạn, công cụ
ít và chỉ đọc. Nếu agent phải sửa file và chạy lệnh cho người dùng thật thì chuyển sang harness có sẵn, vì quyền,
hook và trace đã có và đã thử ở H01; tự viết lại phần đó dễ sai. LangGraph hợp khi luồng là đồ thị nhiều nhánh
cố định cần lưu và chạy tiếp; dự án này chưa có nhu cầu đó và **chưa thử LangGraph**, nên dòng về nó chỉ là theo
tài liệu.

## G9 RAG: khái niệm, định nghĩa, cách đánh giá

- **R01 là grounded generation:** đoạn tài liệu truy hồi được đưa vào ngữ cảnh, câu trả lời dựa trên và dẫn đoạn
  đó. **R02 là đánh giá RAG.**
- **RAG** là quy trình *truy hồi → bổ sung vào ngữ cảnh → sinh câu trả lời* trên một kho tri thức. Kho tài liệu
  không phải là RAG; nó chỉ là nguồn.
- **Đánh giá tách hai phần:** truy hồi (recall@k, MRR: đoạn cần có được lấy lên không) và câu trả lời (câu có bám
  đoạn đã trích không, câu không có đáp án có trả "không tìm thấy" không). Tách ra để biết lỗi ở đâu.

## G9: khi nào cần RAG; classic hay agentic

- **Cần** khi kiến thức nằm ngoài model và lớn hơn mức nên đưa hết vào, thay đổi thường xuyên, hoặc câu trả lời
  phải dẫn nguồn.
- **Không cần** khi vài tài liệu nhỏ đọc hết được, hoặc thứ cần là luật luôn áp dụng (đặt trong system prompt,
  quyền, code).
- **Classic RAG** (truy hồi một lần rồi trả lời, như R01): câu hỏi đơn, muốn rẻ, nhanh, dễ đo.
- **Agentic RAG** (model tự tìm nhiều lượt): câu hỏi nhiều ý, kết quả lần đầu gợi ra truy vấn tiếp theo.

## G9: hai ví dụ R01, R02

- **R01, trợ lý cho người mới:** truy hồi giới hạn ngữ cảnh còn 4 đoạn; trích dẫn `file:dòng` để người đọc mở
  đúng chỗ; code bỏ câu trả lời có câu trích không tồn tại.
- **R02, từ chối khi không có chính sách:** 6 câu không có đáp án, 5 câu trả đúng "không tìm thấy", U04 trượt.
  recall@4 là 100% với câu dùng đúng từ và 71% với câu diễn đạt lại: điểm yếu ở truy hồi.

## PE 14 / AG 17: long context hay truy hồi, và luật dừng

| Tiêu chí | Kho R01 hiện tại (8 file, khoảng 22k ký tự) |
|---|---|
| Kích thước | đủ nhỏ để đưa hết vào; **về riêng kích thước thì long context là đủ** |
| Độ trễ, chi phí | 4 đoạn là 1,4k đến 3,2k ký tự, ít hơn khoảng 7 lần trở lên |
| Bề mặt injection | ít đoạn vào ngữ cảnh hơn; đoạn truy hồi vẫn được coi là dữ liệu |

R01 dùng truy hồi để học và đo truy hồi, và để còn dùng được khi kho lớn lên. Kho này chưa lớn đến mức bắt buộc.

**Luật dừng cho agentic RAG** (quy định, **chưa cài trong code**): với mỗi ý phụ, dừng khi có đoạn từ ít nhất hai
nguồn khác nhau cùng trả lời, hoặc khi hết ngân sách 3 lượt tìm. Hết ngân sách mà chỉ có một nguồn thì trả lời
kèm ghi rõ "chỉ một nguồn"; không có nguồn nào thì "không tìm thấy". Nguồn mâu thuẫn thì nêu cả hai và ưu tiên
bản mới hơn.
