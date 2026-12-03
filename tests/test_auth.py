import sqlite3

import pytest

from twenty import auth, db


def test_email_and_username_are_unique_ignoring_case(new_player):
    _, user = new_player()
    with pytest.raises(auth.AuthError):
        auth.register(user["email"].upper(), "someone_else", "Secret#123")
    with pytest.raises(auth.AuthError):
        auth.register("other@example.com", user["username"].upper(), "Secret#123")


def test_login_by_email_username_or_game_id(new_player):
    _, user = new_player()
    for name in (user["email"], user["username"], user["player_id"]):
        token, _ = auth.login(name, "Secret#123")
        assert auth.user_for_token(token)["id"] == user["id"]
    with pytest.raises(auth.AuthError):
        auth.login(user["email"], "wrong password")


def test_game_id_can_never_change(new_player):
    _, user = new_player()
    with pytest.raises(sqlite3.DatabaseError, match="Game ID"):
        with db.connect() as conn:
            conn.execute("UPDATE users SET player_id = %s WHERE id = %s", ("TQ-HACKED", user["id"]))


def test_temporary_password_works_once_and_forces_a_new_password(new_player):
    _, user = new_player()
    temp = auth.issue_temp_password(user["email"])
    assert temp and temp["email"] == user["email"]
    assert auth.issue_temp_password(user["email"]) is None  # one per minute

    token, logged_in = auth.login(user["username"], temp["password"].lower())  # any case
    assert logged_in["must_change_password"] is True
    with pytest.raises(auth.AuthError):
        auth.login(user["username"], temp["password"])  # single use

    auth.set_new_password(user["id"], "Brand#New456", token)
    _, again = auth.login(user["username"], "Brand#New456")
    assert again["must_change_password"] is False


def test_unknown_email_gets_no_temporary_password():
    assert auth.issue_temp_password("nobody@example.com") is None
