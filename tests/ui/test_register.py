"""Registration page: data-driven boundary cases, duplicates, password storage."""
import pytest

from framework.data_loader import cases, load_csv, resolve
from framework.builders import VALID_PASSWORD
from tests.helpers import fill_unique_names

pytestmark = pytest.mark.ui


@pytest.mark.data_driven
@pytest.mark.parametrize("case", cases(load_csv("register_cases.csv")))
def test_register_cases(ui, db, case):
    username = resolve(fill_unique_names(case["username"], db))
    password = resolve(case["password"])
    confirm = {"": None, "{empty}": ""}.get(case["confirm"], case["confirm"])

    ui.register.load()
    ui.register.register(username, password, confirm)

    if case["expect"] == "success":
        ui.register.wait_for_path("/shop")
        assert ui.shop.logged_in_as() == username.lower()
        assert db.scalar("SELECT COUNT(*) FROM users WHERE username = ?", (username.lower(),)) == 1
    else:
        assert ui.register.message() == case["message"]
        assert ui.register.current_path == "/register"
        if username:
            assert db.scalar("SELECT COUNT(*) FROM users WHERE username = ?", (username.lower(),)) == 0


@pytest.mark.negative
def test_taken_username_is_refused_whatever_its_case(ui, shop_user):
    ui.register.load()
    ui.register.register(shop_user.username.upper(), VALID_PASSWORD)
    assert ui.register.message() == "Username is already taken"
    assert ui.register.current_path == "/register"


@pytest.mark.security
def test_password_is_stored_as_a_hash_not_as_text(ui, db):
    username = "hash_" + __import__("uuid").uuid4().hex[:8]
    ui.register.load()
    ui.register.register(username, VALID_PASSWORD)
    ui.register.wait_for_path("/shop")
    stored = db.scalar("SELECT password_hash FROM users WHERE username = ?", (username,))
    assert VALID_PASSWORD not in stored
    assert "$" in stored and len(stored) > 40
