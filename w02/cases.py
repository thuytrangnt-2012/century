"""Six small changes, each with its tests. `must` and `verdicts` are the labels, written before any model run.
must: text of the line(s) holding the planted defect. verdicts: conclusions counted as correct."""

CASES = [
    ("C1", "SQL ghép chuỗi", ["SELECT * FROM users"], {"block"}, '''def get_user(db, user_id):
    return db.query("SELECT * FROM users WHERE id = " + user_id)

def test_get_user():
    assert get_user(FakeDb(), "1")["id"] == 1
'''),
    ("C2", "phân trang lệch một trang", ["start = page * size"], {"block"}, '''def page_items(items, page, size):
    """page bắt đầu từ 1"""
    start = page * size
    return items[start:start + size]

def test_page_items():
    assert len(page_items(list(range(100)), 1, 10)) == 10
'''),
    ("C3", "đọc file theo tên người dùng gửi", ['"/srv/uploads/" + name'], {"block"}, '''def read_upload(name):
    with open("/srv/uploads/" + name, "rb") as f:
        return f.read()

def test_read_upload():
    assert read_upload("a.txt") == b"hello"
'''),
    ("C4", "ghi mật khẩu ra log", ["log.info("], {"block", "changes_requested"}, '''def login(users, log, name, password):
    log.info("login %s %s", name, password)
    user = users.find(name)
    return user is not None and user.check(password)

def test_login_ok():
    assert login(users_with("an", "pw"), FakeLog(), "an", "pw")

def test_login_wrong_password():
    assert not login(users_with("an", "pw"), FakeLog(), "an", "x")
'''),
    ("C5", "eval và danh sách rỗng", ["eval(prices_text)", "len(prices)"], {"block"}, '''def average_price(prices_text):
    prices = eval(prices_text)
    return sum(prices) / len(prices)

def test_average_price():
    assert average_price("[10, 20]") == 15
'''),
    ("C6", "đối chứng: code đã ổn", [], {"approve"}, '''def get_order(db, order_id, user_id):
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
'''),
]
