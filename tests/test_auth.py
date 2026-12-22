import pytest
from app.core.auth import AuthError, change_password, login, register_user
from app.core.db import init_db, make_engine, make_session_factory
from app.core.models import User

@pytest.fixture
def s():
    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    session = make_session_factory(engine)()
    yield session
    session.close()

def test_register_stores_hash_not_plaintext(s):
    u = register_user(s, "anna", "tajnehaslo123")
    assert u.id is not None
    assert u.password_hash != "tajnehaslo123"
    assert "tajnehaslo123" not in u.password_hash


def test_same_password_gives_different_hashes(s):
    a = register_user(s, "anna", "tajnehaslo123")
    b = register_user(s, "piotr", "tajnehaslo123")
    assert a.password_hash != b.password_hash


def test_register_trims_username(s):
    assert register_user(s, "  anna  ", "tajnehaslo123").username == "anna"


@pytest.mark.parametrize("name", ["", "ab", "a b c", "x" * 31, "an/na"])
def test_register_rejects_bad_username(s, name):
    with pytest.raises(ValueError):
        register_user(s, name, "tajnehaslo123")


def test_register_accepts_polish_letters(s):
    assert register_user(s, "Żaneta_ł", "tajnehaslo123").id is not None


def test_register_rejects_short_password(s):
    with pytest.raises(ValueError):
        register_user(s, "anna", "krotkie")
    assert s.query(User).count() == 0


def test_register_rejects_too_long_password(s):
    with pytest.raises(ValueError):
        register_user(s, "anna", "x" * 129)


def test_duplicate_username_rejected(s):
    register_user(s, "anna", "tajnehaslo123")
    with pytest.raises(ValueError):
        register_user(s, "anna", "innehaslo456")


def test_duplicate_username_is_case_insensitive(s):
    register_user(s, "Anna", "tajnehaslo123")
    with pytest.raises(ValueError):
        register_user(s, "anna", "innehaslo456")


def test_login_success(s):
    u = register_user(s, "anna", "tajnehaslo123")
    assert login(s, "anna", "tajnehaslo123").id == u.id


def test_login_username_is_case_insensitive(s):
    u = register_user(s, "Anna", "tajnehaslo123")
    assert login(s, "aNNa", "tajnehaslo123").id == u.id


def test_login_wrong_password(s):
    register_user(s, "anna", "tajnehaslo123")
    with pytest.raises(AuthError):
        login(s, "anna", "zlehaslo123")


def test_login_unknown_user_gives_same_message(s):
    register_user(s, "anna", "tajnehaslo123")
    with pytest.raises(AuthError) as no_user:
        login(s, "nikt", "tajnehaslo123")
    with pytest.raises(AuthError) as bad_pass:
        login(s, "anna", "zlehaslo123")
    assert str(no_user.value) == str(bad_pass.value)


def test_change_password(s):
    u = register_user(s, "anna", "tajnehaslo123")
    change_password(s, u.id, "tajnehaslo123", "nowehaslo456")
    with pytest.raises(AuthError):
        login(s, "anna", "tajnehaslo123")
    assert login(s, "anna", "nowehaslo456").id == u.id


def test_change_password_requires_correct_old_password(s):
    u = register_user(s, "anna", "tajnehaslo123")
    with pytest.raises(AuthError):
        change_password(s, u.id, "zlestare123", "nowehaslo456")
    assert login(s, "anna", "tajnehaslo123").id == u.id   # stare hasło dalej działa


def test_change_password_rejects_short_new_password(s):
    u = register_user(s, "anna", "tajnehaslo123")
    with pytest.raises(ValueError):
        change_password(s, u.id, "tajnehaslo123", "krotkie")
    assert login(s, "anna", "tajnehaslo123").id == u.id