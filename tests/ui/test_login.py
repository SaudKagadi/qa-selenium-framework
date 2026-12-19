"""Login page: data-driven cases, lockout, keyboard use, cookie safety."""
import pytest

from framework.data_loader import cases, load_csv, resolve

pytestmark = pytest.mark.ui


@pytest.mark.data_driven
@pytest.mark.parametrize("case", cases(load_csv("login_cases.csv")))
def test_login_cases(ui, shop_user, case):
    names = {
        "user": shop_user.username,
        "USER": shop_user.username.upper(),
        "user_padded": f"  {shop_user.username}  ",
        "password": shop_user.password,
        "PASSWORD_UPPER": shop_user.password.upper(),
    }
    ui.login.load()
    ui.login.log_in(resolve(case["username"], names), resolve(case["password"], names))

    if case["expect"] == "success":
        ui.login.wait_for_path("/shop")
        assert ui.shop.logged_in_as() == shop_user.username
    else:
        assert ui.login.message() == case["message"]
        assert ui.login.current_path == "/login"
        assert not ui.login.alert_present(), "text typed into the form must never run as a script"


@pytest.mark.smoke
def test_successful_login_goes_to_shop(ui, shop_user):
    ui.login.load()
    ui.login.log_in(shop_user.username, shop_user.password)
    ui.login.wait_for_path("/shop")
    assert ui.shop.logged_in_as() == shop_user.username


def test_enter_key_submits_the_form(ui, shop_user):
    ui.login.load()
    ui.login.log_in_with_enter_key(shop_user.username, shop_user.password)
    ui.login.wait_for_path("/shop")


def test_password_is_masked_while_typing(ui):
    ui.login.load()
    assert ui.login.password_field_type() == "password"


@pytest.mark.negative
def test_third_wrong_password_locks_the_account(ui, db, shop_user):
    ui.login.load()
    ui.login.log_in(shop_user.username, "WrongPass1!")
    assert ui.login.message() == "Invalid username or password"
    ui.login.log_in(shop_user.username, "WrongPass2!")
    assert ui.login.message() == "Invalid username or password"
    ui.login.log_in(shop_user.username, "WrongPass3!")
    assert ui.login.message() == "Account locked after 3 failed attempts"

    # the right password no longer helps
    ui.login.log_in(shop_user.username, shop_user.password)
    assert ui.login.message() == "Account locked after 3 failed attempts"
    assert ui.login.current_path == "/login"
    assert db.one("SELECT locked, failed_attempts FROM users WHERE username = ?",
                  (shop_user.username,)) == {"locked": 1, "failed_attempts": 3}


@pytest.mark.negative
def test_a_good_login_resets_the_failure_count(ui, db, shop_user):
    ui.login.load()
    ui.login.log_in(shop_user.username, "WrongPass1!")
    ui.login.message()
    ui.login.log_in(shop_user.username, "WrongPass2!")
    ui.login.wait_for_exact_text(ui.login.MESSAGE, "Invalid username or password")
    ui.login.log_in(shop_user.username, shop_user.password)
    ui.login.wait_for_path("/shop")
    assert db.scalar("SELECT failed_attempts FROM users WHERE username = ?", (shop_user.username,)) == 0

    # two more failures now are still below the limit of three
    ui.login.load()
    ui.login.log_in(shop_user.username, "WrongPass3!")
    ui.login.message()
    ui.login.log_in(shop_user.username, "WrongPass4!")
    ui.login.wait_for_exact_text(ui.login.MESSAGE, "Invalid username or password")
    assert db.one("SELECT locked, failed_attempts FROM users WHERE username = ?",
                  (shop_user.username,)) == {"locked": 0, "failed_attempts": 2}


def test_login_page_links_to_registration(ui):
    ui.login.load()
    ui.login.go_to_register()
