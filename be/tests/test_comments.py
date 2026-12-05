from typing import Any

import pytest

from tests.conftest import Desk
from tests.helpers import Headers, set_status


def _url(ticket_id: int, comment_id: int | None = None) -> str:
    base = f"/api/tickets/{ticket_id}/comments"
    return base if comment_id is None else f"{base}/{comment_id}"


def _add(desk: Desk, headers: Headers | None, ticket_id: int, body: Any) -> Any:
    return desk.client.post(
        _url(ticket_id), json={"body": body}, headers=headers
    )


def _comment(
    desk: Desk, headers: Headers, ticket_id: int, body: str = "hi"
) -> int:
    res = _add(desk, headers, ticket_id, body)
    assert res.status_code == 201, res.text
    return int(res.json()["data"]["id"])


def _edit(
    desk: Desk, headers: Headers | None, ticket_id: int, cid: int, body: Any
) -> Any:
    return desk.client.patch(
        _url(ticket_id, cid), json={"body": body}, headers=headers
    )


def _delete(
    desk: Desk, headers: Headers | None, ticket_id: int, cid: int
) -> Any:
    return desk.client.delete(_url(ticket_id, cid), headers=headers)


def _read(desk: Desk, headers: Headers | None, ticket_id: int, cid: int) -> Any:
    return desk.client.get(_url(ticket_id, cid), headers=headers)


def _bodies(
    desk: Desk, headers: Headers, ticket_id: int, query: str = ""
) -> list[str]:
    res = desk.client.get(f"{_url(ticket_id)}{query}", headers=headers)
    assert res.status_code == 200, res.text
    return [c["body"] for c in res.json()["data"]["comments"]]


# --- adding and reading -----------------------------------------------


def test_participants_can_add_comments(desk: Desk) -> None:
    ticket = desk.assigned()

    for headers in (desk.creator, desk.assignee, desk.admin):
        res = _add(desk, headers, ticket, "  Looking into it  ")
        assert res.status_code == 201
        assert res.json()["data"]["body"] == "Looking into it"  # trimmed


def test_comment_shows_its_author_and_ticket(desk: Desk) -> None:
    ticket = desk.assigned()

    res = _add(desk, desk.assignee, ticket, "On it")

    data = res.json()["data"]
    assert data["ticket_id"] == ticket
    assert data["author"]["id"] == desk.assignee_id
    assert data["created_at"] and data["updated_at"]


def test_comments_can_be_added_while_a_ticket_is_still_pending(
    desk: Desk,
) -> None:
    ticket = desk.ticket()

    assert _add(desk, desk.creator, ticket, "Any update?").status_code == 201
    assert _add(desk, desk.admin, ticket, "Triaging").status_code == 201


def test_conversation_is_listed_oldest_first(desk: Desk) -> None:
    ticket = desk.assigned()
    _comment(desk, desk.creator, ticket, "first")
    _comment(desk, desk.assignee, ticket, "second")
    _comment(desk, desk.creator, ticket, "third")

    assert _bodies(desk, desk.creator, ticket) == ["first", "second", "third"]
    assert _bodies(desk, desk.assignee, ticket) == ["first", "second", "third"]


def test_comment_list_is_paginated(desk: Desk) -> None:
    ticket = desk.assigned()
    for n in range(5):
        _comment(desk, desk.creator, ticket, f"c{n}")

    assert _bodies(desk, desk.admin, ticket, "?limit=2") == ["c0", "c1"]
    assert _bodies(desk, desk.admin, ticket, "?limit=2&offset=4") == ["c4"]
    page = desk.client.get(f"{_url(ticket)}?limit=2", headers=desk.admin)
    assert page.json()["data"]["total"] == 5
    for query in ("?limit=0", "?limit=201", "?offset=-1"):
        res = desk.client.get(f"{_url(ticket)}{query}", headers=desk.admin)
        assert res.status_code == 422, query


def test_get_one_comment(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "hello")

    res = _read(desk, desk.assignee, ticket, cid)

    assert res.status_code == 200
    assert res.json()["data"]["body"] == "hello"
    assert _read(desk, desk.assignee, ticket, 9999).status_code == 404


def test_comments_belong_to_one_ticket(desk: Desk) -> None:
    first = desk.assigned()
    second = desk.assigned()
    cid = _comment(desk, desk.creator, first, "only on the first")

    assert _read(desk, desk.creator, second, cid).status_code == 404
    assert _edit(desk, desk.creator, second, cid, "x").status_code == 404
    assert _delete(desk, desk.creator, second, cid).status_code == 404
    assert _bodies(desk, desk.creator, second) == []


def test_people_outside_the_ticket_see_nothing(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "private")

    for headers in (desk.other,):
        assert _add(desk, headers, ticket, "hi").status_code == 404
        assert desk.client.get(_url(ticket), headers=headers).status_code == 404
        assert _read(desk, headers, ticket, cid).status_code == 404
        assert _edit(desk, headers, ticket, cid, "x").status_code == 404
        assert _delete(desk, headers, ticket, cid).status_code == 404


def test_comments_need_login(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket)

    assert _add(desk, None, ticket, "hi").status_code == 401
    assert desk.client.get(_url(ticket)).status_code == 401
    assert _read(desk, None, ticket, cid).status_code == 401
    assert _edit(desk, None, ticket, cid, "x").status_code == 401
    assert _delete(desk, None, ticket, cid).status_code == 401


def test_comments_on_an_unknown_ticket_return_404(desk: Desk) -> None:
    assert _add(desk, desk.admin, 9999, "hi").status_code == 404
    assert desk.client.get(_url(9999), headers=desk.admin).status_code == 404


@pytest.mark.parametrize("body", ["", "   ", None, 5, "x" * 5001])
def test_comment_body_is_validated(desk: Desk, body: Any) -> None:
    ticket = desk.assigned()

    assert _add(desk, desk.creator, ticket, body).status_code == 422
    missing = desk.client.post(_url(ticket), json={}, headers=desk.creator)
    assert missing.status_code == 422


# --- editing ----------------------------------------------------------


def test_author_can_edit_their_comment(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "typo")

    res = _edit(desk, desk.creator, ticket, cid, "fixed")

    assert res.status_code == 200
    assert res.json()["data"]["body"] == "fixed"
    assert _bodies(desk, desk.creator, ticket) == ["fixed"]


def test_only_the_author_can_edit_even_an_admin(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "mine")

    for headers in (desk.assignee, desk.admin):
        res = _edit(desk, headers, ticket, cid, "changed")
        assert res.status_code == 403
        assert res.json()["message"] == "Only the author can edit a comment"
    assert _bodies(desk, desk.creator, ticket) == ["mine"]


def test_edit_validates_the_body(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket)

    for body in ("", "  ", None, "x" * 5001):
        assert _edit(desk, desk.creator, ticket, cid, body).status_code == 422
    assert _edit(desk, desk.creator, ticket, 9999, "x").status_code == 404


# --- deleting ---------------------------------------------------------


def test_author_can_delete_their_comment(desk: Desk) -> None:
    ticket = desk.assigned()
    keep = _comment(desk, desk.creator, ticket, "keep")
    gone = _comment(desk, desk.creator, ticket, "gone")

    res = _delete(desk, desk.creator, ticket, gone)

    assert res.status_code == 200
    assert res.json()["message"] == "comment deleted"
    assert _bodies(desk, desk.creator, ticket) == ["keep"]
    assert _read(desk, desk.creator, ticket, gone).status_code == 404
    assert _read(desk, desk.creator, ticket, keep).status_code == 200


def test_admin_can_delete_anyones_comment(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "rude")

    assert _delete(desk, desk.admin, ticket, cid).status_code == 200
    assert _bodies(desk, desk.admin, ticket) == []


def test_other_participants_cannot_delete_someone_elses_comment(
    desk: Desk,
) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "mine")

    res = _delete(desk, desk.assignee, ticket, cid)

    assert res.status_code == 403
    assert _bodies(desk, desk.creator, ticket) == ["mine"]


def test_deleting_twice_returns_404(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket)
    _delete(desk, desk.creator, ticket, cid)

    assert _delete(desk, desk.creator, ticket, cid).status_code == 404


# --- closed tickets are read-only -------------------------------------


def test_closed_ticket_comments_are_read_only(desk: Desk) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "before closing")
    set_status(desk.client, desk.creator, ticket, "closed")

    add = _add(desk, desk.creator, ticket, "after")
    edit = _edit(desk, desk.creator, ticket, cid, "changed")
    delete = _delete(desk, desk.admin, ticket, cid)

    for res in (add, edit, delete):
        assert res.status_code == 409
        assert "read-only" in res.json()["message"]
    assert _bodies(desk, desk.assignee, ticket) == ["before closing"]
    assert _read(desk, desk.creator, ticket, cid).status_code == 200
