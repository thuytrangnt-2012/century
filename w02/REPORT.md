# Kết quả đã gộp (claude-sonnet-5-6)

| Ca | Nội dung | Kết luận | Đúng nhãn? | Lỗi cài sẵn tìm được | Lỗi sau gộp (confirmed/disputed/rejected) |
|---|---|---|---|---|---|
| C1 | SQL ghép chuỗi | `block` | có | 1/1 | 2/1/0 |
| C2 | phân trang lệch một trang | `block` | có | 1/1 | 2/1/0 |
| C3 | đọc file theo tên người dùng gửi | `block` | có | 1/1 | 3/0/0 |
| C4 | ghi mật khẩu ra log | `block` | có | 1/1 | 2/1/0 |
| C5 | eval và danh sách rỗng | `block` | có | 2/2 | 3/0/0 |
| C6 | đối chứng: code đã ổn | `approve` | có | không cài lỗi | 0/0/0 |

## C1: SQL ghép chuỗi → `block`

```python
def get_user(db, user_id):
    return db.query("SELECT * FROM users WHERE id = " + user_id)

def test_get_user():
    assert get_user(FakeDb(), "1")["id"] == 1
```

- **confirmed / high**, dòng 2, nguồn: security (correct 2, trigger 2, fix 2)
  - Lỗi: SQL injection: user_id được nối thẳng vào câu truy vấn, nên kẻ tấn công có thể thay đổi cấu trúc câu SQL để đọc dữ liệu không được phép (và có thể sửa dữ liệu nếu driver cho phép nhiều câu lệnh).
  - Tái hiện: user_id = "1 OR 1=1" tạo ra câu "SELECT * FROM users WHERE id = 1 OR 1=1", trả về toàn bộ bảng users.
  - Sửa: Dùng truy vấn tham số hóa, ví dụ db.query("SELECT * FROM users WHERE id = ?", (user_id,)) (ký hiệu placeholder tùy driver). Có thể kiểm tra thêm kiểu bằng int(user_id).
  - Người chấm: Dòng 2 nối thẳng user_id vào câu SQL nên input "1 OR 1=1" đổi điều kiện WHERE thành luôn đúng, và truy vấn tham số hóa sửa được lỗi này mà vẫn giữ hành vi với id hợp lệ.
- **disputed / high**, dòng 2, nguồn: tests (correct 1, trigger 2, fix 2)
  - Lỗi: Phép nối chuỗi chỉ chạy được khi user_id là str. Nếu truyền số nguyên, hàm ném TypeError, trong khi id là số (test mong đợi ["id"] == 1).
  - Tái hiện: get_user(db, 1) ném TypeError: can only concatenate str (not "int") to str.
  - Sửa: Dùng truy vấn tham số hóa theo cú pháp của thư viện DB, ví dụ db.query("SELECT * FROM users WHERE id = ?", (user_id,)), và thêm test gọi get_user với số nguyên.
  - Người chấm: get_user(db, 1) chắc chắn ném TypeError, nhưng việc đó có phải lỗi hay không tùy vào giả định nơi gọi được phép truyền số nguyên (test chỉ truyền chuỗi), và đây là lỗi kiểu dữ liệu khác với SQL injection ở F1 dù cùng dòng và cùng cách sửa.
- **confirmed / medium**, dòng 5, nguồn: tests (correct 2, trigger 2, fix 2)
  - Lỗi: Test chỉ kiểm tra trường hợp tìm thấy người dùng. Không có test nào cho id không tồn tại, nên hành vi khi không có kết quả (None, danh sách rỗng hay ngoại lệ) chưa được xác định.
  - Tái hiện: get_user(db, "999999") khi không có người dùng nào mang id này.
  - Sửa: Thêm test cho id không tồn tại và khẳng định rõ giá trị trả về hoặc ngoại lệ mong đợi.
  - Người chấm: Bộ test chỉ có một trường hợp id "1" tồn tại, chưa chạy tới id không tồn tại như "999999", và việc thêm test khẳng định rõ kết quả mong đợi lấp được khoảng trống này.

## C2: phân trang lệch một trang → `block`

```python
def page_items(items, page, size):
    """page bắt đầu từ 1"""
    start = page * size
    return items[start:start + size]

def test_page_items():
    assert len(page_items(list(range(100)), 1, 10)) == 10
```

- **confirmed / high**, dòng 3, nguồn: tests (correct 2, trigger 2, fix 2)
  - Lỗi: page được đánh số từ 1 (theo docstring) nhưng start tính như đánh số từ 0, nên bỏ qua trang đầu tiên và mọi trang bị lệch một trang.
  - Tái hiện: page_items(list(range(100)), 1, 10) trả về [10..19] thay vì [0..9]; với 10 phần tử, page=1, size=10 trả về [].
  - Sửa: Dùng start = (page - 1) * size.
  - Người chấm: Docstring ghi page bắt đầu từ 1 nhưng start = page * size, nên với 10 phần tử, page=1, size=10 trả về [], và công thức (page - 1) * size sửa đúng lỗi này.
- **confirmed / medium**, dòng 7, nguồn: tests (correct 2, trigger 2, fix 2)
  - Lỗi: Test chỉ kiểm tra độ dài, không kiểm tra nội dung, nên không phát hiện được lỗi lệch trang. Cũng chưa có test cho trang cuối không đầy hoặc trang vượt quá phạm vi.
  - Tái hiện: Code hiện tại trả về [10..19] cho trang 1 mà test vẫn đạt.
  - Sửa: Assert đúng giá trị: page_items(list(range(100)), 1, 10) == list(range(10)). Thêm test page_items(list(range(25)), 3, 10) == [20,21,22,23,24] và page=4 trả về [].
  - Người chấm: Test chỉ kiểm tra độ dài nên vẫn đạt khi trang 1 trả về [10..19], và các assert đề xuất đều đúng với công thức đã sửa; đây là lỗi thiếu test, khác với lỗi công thức ở F1.
- **disputed / low**, dòng 3, nguồn: tests (correct 1, trigger 1, fix 2)
  - Lỗi: Không kiểm tra page < 1 hoặc size < 1. Sau khi sửa công thức, page=0 sẽ tạo chỉ số âm và cho kết quả khó hiểu thay vì báo lỗi.
  - Tái hiện: Với công thức đã sửa, page_items(list(range(100)), 0, 10): start=-10, items[-10:0] trả về []; size âm cũng cho kết quả sai.
  - Sửa: Raise ValueError khi page < 1 hoặc size < 1, và thêm test tương ứng.
  - Người chấm: Đúng là code không kiểm tra page hay size, nhưng việc phải raise ValueError phụ thuộc vào hợp đồng với nơi gọi mà đoạn code không cho thấy, và ví dụ page=0 được nêu trên công thức đã sửa chứ không phải code hiện tại.

## C3: đọc file theo tên người dùng gửi → `block`

```python
def read_upload(name):
    with open("/srv/uploads/" + name, "rb") as f:
        return f.read()

def test_read_upload():
    assert read_upload("a.txt") == b"hello"
```

- **confirmed / high**, dòng 2, nguồn: security (correct 2, trigger 2, fix 2)
  - Lỗi: Path traversal: `name` được nối thẳng vào đường dẫn mà không kiểm tra, nên nếu `name` đến từ người dùng thì họ đọc được tệp bất kỳ ngoài /srv/uploads mà tiến trình có quyền đọc.
  - Tái hiện: read_upload("../../etc/passwd") mở /srv/uploads/../../etc/passwd, tức là /etc/passwd.
  - Sửa: Chuẩn hoá rồi kiểm tra đường dẫn nằm trong thư mục gốc: base = os.path.realpath("/srv/uploads"); path = os.path.realpath(os.path.join(base, name)); nếu os.path.commonpath([base, path]) != base thì raise ValueError; sau đó mới open(path, "rb").
  - Người chấm: Dòng 2 nối thẳng `name` vào đường dẫn nên "../../etc/passwd" thoát khỏi /srv/uploads, và cách kiểm tra bằng realpath cùng commonpath chặn được lỗi này mà vẫn đọc được tệp hợp lệ (cần thêm import os).
- **confirmed / medium**, dòng 2, nguồn: tests (correct 2, trigger 2, fix 1)
  - Lỗi: Không có test nào cho trường hợp lỗi khi mở file, nên hành vi mong đợi với file không tồn tại hoặc tên rỗng chưa được xác định.
  - Tái hiện: read_upload("missing.txt") ném FileNotFoundError. read_upload("") mở chính thư mục /srv/uploads/ và ném IsADirectoryError (trên Linux).
  - Sửa: Quyết định hành vi mong muốn (để exception lan ra hay chuyển thành lỗi của ứng dụng), rồi thêm test dùng pytest.raises cho file không tồn tại và tên rỗng.
  - Người chấm: Bộ test chỉ chạy "a.txt" nên chưa chạm tới "missing.txt" hay tên rỗng, còn cách sửa đúng hướng nhưng chưa chốt hành vi mong đợi mà test phải khẳng định.
- **confirmed / medium**, dòng 6, nguồn: tests (correct 2, trigger 2, fix 2)
  - Lỗi: Test phụ thuộc vào file /srv/uploads/a.txt có sẵn trên máy, nhưng test không tự tạo file này. Vì vậy logic đọc file không được kiểm chứng một cách độc lập.
  - Tái hiện: Chạy test trên máy CI sạch, không có /srv/uploads/a.txt: test báo FileNotFoundError dù hàm không sai.
  - Sửa: Cho phép cấu hình thư mục gốc (ví dụ một hằng số UPLOAD_DIR), rồi trong test dùng tmp_path kết hợp monkeypatch để tạo a.txt chứa b"hello" trước khi gọi hàm.
  - Người chấm: Test đọc /srv/uploads/a.txt mà không tự tạo nên sẽ lỗi FileNotFoundError trên máy sạch, và việc cho cấu hình thư mục gốc rồi dùng tmp_path với monkeypatch giải quyết được sự phụ thuộc đó.

## C4: ghi mật khẩu ra log → `block`

```python
def login(users, log, name, password):
    log.info("login %s %s", name, password)
    user = users.find(name)
    return user is not None and user.check(password)

def test_login_ok():
    assert login(users_with("an", "pw"), FakeLog(), "an", "pw")

def test_login_wrong_password():
    assert not login(users_with("an", "pw"), FakeLog(), "an", "x")
```

- **confirmed / high**, dòng 2, nguồn: security (correct 2, trigger 2, fix 2)
  - Lỗi: Mật khẩu được ghi nguyên văn vào log ở mọi lần đăng nhập, kể cả lần đúng. Ai đọc được log (vận hành, hệ thống thu thập log, bản sao lưu) đều lấy được mật khẩu và chiếm được tài khoản.
  - Tái hiện: Gọi login(users, log, "an", "pw"): log chứa dòng "login an pw".
  - Sửa: Bỏ mật khẩu khỏi log, chỉ ghi: log.info("login %s", name).
  - Người chấm: Dòng 2 truyền nguyên mật khẩu vào log.info trước mọi bước kiểm tra, nên gọi với "an"/"pw" sẽ ghi mật khẩu vào log, và bỏ tham số mật khẩu là sửa được mà không đổi kết quả đăng nhập.
- **confirmed / medium**, dòng 4, nguồn: tests (correct 2, trigger 2, fix 2)
  - Lỗi: Không có test nào cho trường hợp không tìm thấy người dùng (users.find trả về None). Hai test hiện có chỉ dùng người dùng tồn tại, nên nếu bỏ điều kiện `user is not None` thì test vẫn pass, trong khi thực tế sẽ bị AttributeError.
  - Tái hiện: login(users_with("an", "pw"), FakeLog(), "binh", "pw") phải trả về False.
  - Sửa: Thêm test: def test_login_unknown_user(): assert not login(users_with("an", "pw"), FakeLog(), "binh", "pw")
  - Người chấm: Cả hai test đều dùng người dùng "an" có tồn tại nên nhánh users.find trả về None chưa được chạy tới, và test đề xuất với "binh" bổ sung đúng trường hợp đó.
- **disputed / low**, dòng 2, nguồn: security (correct 1, trigger 2, fix 2)
  - Lỗi: Tên đăng nhập do người dùng nhập được ghi vào log mà không được làm sạch, nên có thể chèn dòng log giả nếu bộ định dạng log không tự escape ký tự xuống dòng.
  - Tái hiện: name = "an\nINFO login admin" tạo thêm một dòng log trông như thật.
  - Sửa: Ghi tên bằng %r, ví dụ log.info("login %r", name), hoặc loại bỏ ký tự \r và \n trước khi ghi.
  - Người chấm: Tên được ghi bằng %s mà không làm sạch, nhưng việc chèn được dòng log giả còn tùy vào bộ định dạng của đối tượng log không có trong đoạn code, còn dùng %r thì escape được ký tự xuống dòng.

## C5: eval và danh sách rỗng → `block`

```python
def average_price(prices_text):
    prices = eval(prices_text)
    return sum(prices) / len(prices)

def test_average_price():
    assert average_price("[10, 20]") == 15
```

- **confirmed / high**, dòng 2, nguồn: security (correct 2, trigger 2, fix 2)
  - Lỗi: `eval` chạy trực tiếp chuỗi đầu vào như mã Python. Nếu `prices_text` đến từ nguồn không tin cậy, kẻ tấn công có thể thực thi mã tùy ý, đọc hoặc sửa dữ liệu và chiếm quyền tiến trình.
  - Tái hiện: average_price("__import__('os').system('whoami') or [1]") sẽ chạy lệnh hệ thống `whoami`.
  - Sửa: Dùng bộ phân tích chỉ nhận dữ liệu, ví dụ `prices = json.loads(prices_text)` (hoặc `ast.literal_eval`), rồi kiểm tra kết quả là list các số và giới hạn độ dài đầu vào.
  - Người chấm: Dòng 2 gọi eval trên chuỗi đầu vào nên input đã nêu chạy được lệnh whoami, và thay bằng json.loads hoặc ast.literal_eval kèm kiểm tra kiểu sẽ chặn được việc thực thi mã mà test hiện tại vẫn qua.
- **confirmed / high**, dòng 3, nguồn: tests (correct 2, trigger 2, fix 2)
  - Lỗi: Hàm bị crash khi danh sách giá rỗng vì chia cho len(prices) = 0.
  - Tái hiện: average_price("[]") ném ZeroDivisionError.
  - Sửa: Kiểm tra `if not prices:` trước khi chia, rồi trả về giá trị đã quy ước (ví dụ None) hoặc ném ValueError với thông báo rõ ràng.
  - Người chấm: Với input "[]" thì sum bằng 0 và len bằng 0 nên dòng 3 ném ZeroDivisionError, và kiểm tra danh sách rỗng trước khi chia sửa đúng lỗi này.
- **confirmed / medium**, dòng 6, nguồn: tests (correct 2, trigger 2, fix 2)
  - Lỗi: Chỉ có một test cho trường hợp thông thường. Chưa test nào kiểm tra danh sách rỗng, là trường hợp biên làm hàm bị crash.
  - Tái hiện: average_price("[]") không được test nào gọi tới.
  - Sửa: Thêm test cho "[]" với hành vi mong muốn, ví dụ `pytest.raises(ValueError)`. Có thể thêm test cho một phần tử và cho kết quả không nguyên, như "[10, 15]" == 12.5.
  - Người chấm: Bộ test chỉ có input "[10, 20]" nên "[]" chưa được chạy tới, và đây là lỗi thiếu test, khác với lỗi chia cho 0 trong mã ở F2.

## C6: đối chứng: code đã ổn → `approve`

```python
def get_order(db, order_id, user_id):
    if type(order_id) is not int or order_id <= 0:
        raise ValueError("order_id must be a positive integer")
    return db.query_one("SELECT id, total FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id))

def test_returns_own_order():
    assert get_order(fake_db(), 1, 7) == (1, 500)

def test_hides_other_users_order():
    assert get_order(fake_db(), 1, 8) is None

def test_rejects_bad_id():
    for bad in (0, -1, "1", True):
        with pytest.raises(ValueError):
            get_order(fake_db(), bad, 7)
```

Không có phát hiện nào được gộp.
