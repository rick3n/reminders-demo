"""
Given/When/Then tests for the reminders demo.
Covers: auth, CRUD, search, IDOR, CSRF, input validation, security headers.
"""
from __future__ import annotations

import re

# --------------------------- Auth ------------------------------------------

def test_given_unauthenticated_when_accessing_index_then_redirect_to_login(client):
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code in (302, 303)
    assert "/login" in resp.headers["Location"]


def test_given_new_user_when_registering_then_can_log_in(client, csrf):
    token = csrf("/register")
    r = client.post(
        "/register",
        data={"username": "bob", "password": "password123", "_csrf": token},
        follow_redirects=False,
    )
    assert r.status_code in (302, 303)

    token = csrf("/login")
    r = client.post(
        "/login",
        data={"username": "bob", "password": "password123", "_csrf": token},
        follow_redirects=False,
    )
    assert r.status_code in (302, 303)


def test_given_short_password_when_registering_then_rejected(client, csrf):
    token = csrf("/register")
    r = client.post(
        "/register",
        data={"username": "carol", "password": "short", "_csrf": token},
    )
    assert r.status_code == 400
    assert b"Wachtwoord" in r.data


def test_given_wrong_password_when_logging_in_then_rejected(client, csrf, register_and_login):
    register_and_login("dave", "password123")
    # fresh client state
    client.get("/logout")  # will 400 without CSRF but that's fine
    token = csrf("/login")
    r = client.post(
        "/login",
        data={"username": "dave", "password": "WRONG", "_csrf": token},
    )
    assert r.status_code == 401


# --------------------------- CRUD ------------------------------------------

def test_given_logged_in_user_when_creating_reminder_then_listed(client, register_and_login, csrf):
    register_and_login()
    token = csrf("/")
    r = client.post(
        "/reminders",
        data={"text": "Koop melk", "_csrf": token},
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"Koop melk" in r.data


def test_given_reminder_when_editing_then_updated(client, register_and_login, csrf):
    register_and_login()
    token = csrf("/")
    client.post("/reminders", data={"text": "origineel", "_csrf": token})
    # find id
    html = client.get("/").get_data(as_text=True)
    m = re.search(r'/reminders/(\d+)/edit', html)
    assert m, html
    rid = int(m.group(1))

    token = csrf(f"/reminders/{rid}/edit")
    r = client.post(
        f"/reminders/{rid}/edit",
        data={"text": "gewijzigd", "_csrf": token},
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"gewijzigd" in r.data
    assert b"origineel" not in r.data


def test_given_reminder_when_deleting_then_gone(client, register_and_login, csrf):
    register_and_login()
    token = csrf("/")
    client.post("/reminders", data={"text": "wegwerp", "_csrf": token})
    html = client.get("/").get_data(as_text=True)
    rid = int(re.search(r'/reminders/(\d+)/edit', html).group(1))

    token = csrf("/")
    r = client.post(f"/reminders/{rid}/delete", data={"_csrf": token},
                    follow_redirects=True)
    assert r.status_code == 200
    assert b"wegwerp" not in r.data


# --------------------------- Search & tags ---------------------------------

def test_given_many_reminders_when_searching_then_only_matches_returned(
    client, register_and_login, csrf
):
    register_and_login()
    token = csrf("/")
    for text in ["koop melk", "boek vliegticket", "bel tandarts"]:
        client.post("/reminders", data={"text": text, "_csrf": token})
    html = client.get("/?q=tand").get_data(as_text=True)
    assert "tandarts" in html
    assert "vliegticket" not in html


def test_given_tagged_reminders_when_filtering_by_tag_then_only_matches(
    client, register_and_login, csrf
):
    register_and_login()
    token = csrf("/")
    client.post("/reminders",
                data={"text": "A", "tag": "werk", "_csrf": token})
    client.post("/reminders",
                data={"text": "B", "tag": "thuis", "_csrf": token})
    html = client.get("/?tag=werk").get_data(as_text=True)
    assert "#werk" in html
    assert "#thuis" not in html


# --------------------------- Security: IDOR --------------------------------

def test_given_two_users_when_user_accesses_others_reminder_then_404(
    client, register_and_login, csrf
):
    # user A creates
    register_and_login("alice", "password123")
    token = csrf("/")
    client.post("/reminders", data={"text": "geheim van alice", "_csrf": token})
    html = client.get("/").get_data(as_text=True)
    rid = int(re.search(r'/reminders/(\d+)/edit', html).group(1))
    # logout alice
    token = csrf("/")
    client.post("/logout", data={"_csrf": token})

    # bob registers + logs in
    register_and_login("bob", "password123")
    # edit page for alice's reminder
    r = client.get(f"/reminders/{rid}/edit")
    assert r.status_code == 404
    # delete too
    token = csrf("/")
    r = client.post(f"/reminders/{rid}/delete", data={"_csrf": token})
    assert r.status_code == 404
    # and bob's index should not contain it
    html = client.get("/").get_data(as_text=True)
    assert "geheim van alice" not in html


# --------------------------- Security: CSRF --------------------------------

def test_given_logged_in_user_when_posting_without_csrf_then_400(
    client, register_and_login
):
    register_and_login()
    r = client.post("/reminders", data={"text": "hax"})
    assert r.status_code == 400


def test_given_logged_in_user_when_posting_wrong_csrf_then_400(
    client, register_and_login
):
    register_and_login()
    r = client.post("/reminders", data={"text": "hax", "_csrf": "wrong"})
    assert r.status_code == 400


# --------------------------- Security headers ------------------------------

def test_given_any_request_when_responding_then_security_headers_set(client):
    r = client.get("/login")
    assert "Content-Security-Policy" in r.headers
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("Referrer-Policy") == "same-origin"


# --------------------------- Input validation ------------------------------

def test_given_empty_text_when_creating_then_flashed_error(
    client, register_and_login, csrf
):
    register_and_login()
    token = csrf("/")
    r = client.post("/reminders",
                    data={"text": "   ", "_csrf": token},
                    follow_redirects=True)
    assert r.status_code == 200
    assert b"Tekst is verplicht" in r.data


def test_given_invalid_datetime_when_creating_then_flashed_error(
    client, register_and_login, csrf
):
    register_and_login()
    token = csrf("/")
    r = client.post(
        "/reminders",
        data={"text": "x", "remind_at": "NOT A DATE", "_csrf": token},
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"Ongeldige datum" in r.data


def test_given_xss_attempt_when_displayed_then_escaped(
    client, register_and_login, csrf
):
    register_and_login()
    token = csrf("/")
    payload = "<script>alert(1)</script>"
    client.post("/reminders", data={"text": payload, "_csrf": token})
    html = client.get("/").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_given_duplicate_username_when_registering_then_rejected(client, csrf):
    token = csrf("/register")
    client.post("/register",
                data={"username": "eva", "password": "password123", "_csrf": token})
    token = csrf("/register")
    r = client.post("/register",
                    data={"username": "eva", "password": "password123", "_csrf": token})
    assert r.status_code == 400
    assert "al in gebruik".encode("utf-8") in r.data
