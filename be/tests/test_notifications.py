from typing import Any

import pytest

from app.models import UserRole
from tests.conftest import Desk, register
from tests.helpers import (
    TICKETS,
    Headers,
    assign_ticket,
    create_ticket,
    set_status,
)

NOTIFICATIONS = "/api/notifications"


def _inbox(
    desk: Desk, headers: Headers, query: str = ""
) -> list[dict[str, Any]]:
    res = desk.client.get(f"{NOTIFICATIONS}{query}", headers=headers)
    assert res.status_code == 200, res.text
    return list(res.json()["data"]["notifications"])


def _types(items: list[dict[str, Any]]) -> list[str]:
    return [n["type"] for n in items]


def _unread(desk: Desk, headers: Headers) -> int:
    res = desk.client.get(f"{NOTIFICATIONS}/unread-count", headers=headers)
    return int(res.json()["data"]["unread"])


def _comment(desk: Desk, headers: Headers, ticket: int, body: str) -> Any:
    return desk.client.post(
        f"{TICKETS}/{ticket}/comments", json={"body": body}, headers=headers
    )


def _second_member(desk: Desk) -> int:
    """Put the 'other' customer in the backend team so they can be assigned."""
    res = desk.client.post(
        f"/api/users/{desk.other_id}/teams",
        json={"team_ids": [desk.team_id]},
        headers=desk.admin,
    )
    assert res.status_code == 200
    return desk.other_id


# --- new tickets tell the admins ---------------------------------------


def test_new_ticket_notifies_every_admin(desk: Desk) -> None:
    second_admin = register(desk.client, "admin2@example.com", UserRole.ADMIN)

    ticket = desk.ticket(title="Printer jammed")

    for headers in (desk.admin, second_admin):
        items = _inbox(desk, headers)
        assert _types(items) == ["new_ticket"]
        assert items[0]["ticket_id"] == ticket
        assert f"filed ticket #{ticket}" in items[0]["message"]
        assert "Printer jammed" in items[0]["message"]
        assert items[0]["actor"]["id"] == desk.creator_id
        assert items[0]["read"] is False
    for headers in (desk.creator, desk.assignee, desk.other):
        assert _inbox(desk, headers) == []


def test_an_admin_filing_a_ticket_is_not_told_about_it(desk: Desk) -> None:
    second_admin = register(desk.client, "admin2@example.com", UserRole.ADMIN)

    assert create_ticket(desk.client, desk.admin).status_code == 201

    assert _inbox(desk, desk.admin) == []
    assert _types(_inbox(desk, second_admin)) == ["new_ticket"]


def test_a_rejected_ticket_notifies_nobody(desk: Desk) -> None:
    res = desk.client.post(TICKETS, json={"title": ""}, headers=desk.creator)

    assert res.status_code == 422
    assert _inbox(desk, desk.admin) == []


# --- assignment --------------------------------------------------------


def test_assigning_tells_the_creator_and_the_assignee(desk: Desk) -> None:
    ticket = desk.ticket(title="VPN drops")
    before = len(_inbox(desk, desk.admin))

    assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.assignee_id
    )

    creator = _inbox(desk, desk.creator)
    assignee = _inbox(desk, desk.assignee)
    assert _types(creator) == ["assigned"]
    assert "was assigned to" in creator[0]["message"]
    assert "(backend)" in creator[0]["message"]
    assert _types(assignee) == ["assigned_to_you"]
    assert f"#{ticket} was assigned to you" in assignee[0]["message"]
    assert creator[0]["actor"]["id"] == desk.admin_id
    assert len(_inbox(desk, desk.admin)) == before  # the admin did it


def test_reassigning_tells_the_new_assignee_and_the_creator_again(
    desk: Desk,
) -> None:
    ticket = desk.assigned()
    newcomer = _second_member(desk)

    res = assign_ticket(desk.client, desk.admin, ticket, desk.team_id, newcomer)

    assert res.status_code == 200
    assert _types(_inbox(desk, desk.other)) == ["assigned_to_you"]
    assert _types(_inbox(desk, desk.creator)) == ["assigned", "assigned"]


def test_assigning_to_the_same_person_again_is_not_news(desk: Desk) -> None:
    ticket = desk.assigned()
    count = len(_inbox(desk, desk.creator))

    assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.assignee_id
    )

    assert len(_inbox(desk, desk.creator)) == count
    assert len(_inbox(desk, desk.assignee)) == 1


def test_assigning_through_the_edit_endpoint_notifies_too(desk: Desk) -> None:
    ticket = desk.ticket()

    desk.client.patch(
        f"{TICKETS}/{ticket}",
        json={"team_id": desk.team_id, "assigned_to_id": desk.assignee_id},
        headers=desk.admin,
    )

    assert _types(_inbox(desk, desk.creator)) == ["assigned"]
    assert _types(_inbox(desk, desk.assignee)) == ["assigned_to_you"]


def test_a_creator_who_is_also_the_assignee_gets_one_message(
    desk: Desk,
) -> None:
    desk.client.post(
        f"/api/users/{desk.creator_id}/teams",
        json={"team_ids": [desk.team_id]},
        headers=desk.admin,
    )
    ticket = desk.ticket()

    assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.creator_id
    )

    assert _types(_inbox(desk, desk.creator)) == ["assigned_to_you"]


def test_a_refused_assignment_notifies_nobody(desk: Desk) -> None:
    ticket = desk.ticket()

    res = assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.other_id
    )  # other is not in the team

    assert res.status_code == 409
    assert _inbox(desk, desk.creator) == []
    assert _inbox(desk, desk.other) == []


# --- status changes ----------------------------------------------------


def test_assignee_moving_a_ticket_tells_the_creator_only(desk: Desk) -> None:
    ticket = desk.assigned()
    creator_before = len(_inbox(desk, desk.creator))
    assignee_before = len(_inbox(desk, desk.assignee))

    set_status(desk.client, desk.assignee, ticket, "in_progress")

    new = _inbox(desk, desk.creator)[0]
    assert new["type"] == "status_changed"
    assert f"moved ticket #{ticket} to In progress" in new["message"]
    assert len(_inbox(desk, desk.creator)) == creator_before + 1
    assert len(_inbox(desk, desk.assignee)) == assignee_before


def test_an_admin_moving_a_ticket_tells_creator_and_assignee(
    desk: Desk,
) -> None:
    ticket = desk.assigned()
    creator_before = len(_inbox(desk, desk.creator))
    assignee_before = len(_inbox(desk, desk.assignee))

    set_status(desk.client, desk.admin, ticket, "in_progress")

    assert len(_inbox(desk, desk.creator)) == creator_before + 1
    assert len(_inbox(desk, desk.assignee)) == assignee_before + 1


def test_sending_a_ticket_back_tells_the_assignee(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.assignee, ticket, "in_progress")
    set_status(desk.client, desk.assignee, ticket, "in_review")
    before = len(_inbox(desk, desk.assignee))

    set_status(desk.client, desk.creator, ticket, "in_progress")

    newest = _inbox(desk, desk.assignee)[0]
    assert newest["type"] == "status_changed"
    assert "to In progress" in newest["message"]
    assert len(_inbox(desk, desk.assignee)) == before + 1


def test_closing_tells_the_assignee_and_nobody_else(desk: Desk) -> None:
    ticket = desk.assigned()
    creator_before = len(_inbox(desk, desk.creator))
    admin_before = len(_inbox(desk, desk.admin))

    set_status(desk.client, desk.creator, ticket, "closed")

    newest = _inbox(desk, desk.assignee)[0]
    assert newest["type"] == "closed"
    assert f"closed ticket #{ticket}" in newest["message"]
    assert len(_inbox(desk, desk.creator)) == creator_before  # they did it
    assert len(_inbox(desk, desk.admin)) == admin_before


def test_a_refused_status_change_notifies_nobody(desk: Desk) -> None:
    ticket = desk.assigned()
    before = len(_inbox(desk, desk.creator))

    res = set_status(desk.client, desk.creator, ticket, "in_progress")

    assert res.status_code == 403  # only the assignee or an admin may
    assert len(_inbox(desk, desk.creator)) == before


# --- comments ----------------------------------------------------------


def test_a_comment_tells_the_other_side(desk: Desk) -> None:
    ticket = desk.assigned()
    creator_before = len(_inbox(desk, desk.creator))
    assignee_before = len(_inbox(desk, desk.assignee))

    _comment(desk, desk.creator, ticket, "Any update on this?")
    _comment(desk, desk.assignee, ticket, "Working on it now")

    to_assignee = _inbox(desk, desk.assignee)[0]
    to_creator = _inbox(desk, desk.creator)[0]
    assert to_assignee["type"] == "comment"
    assert "Any update on this?" in to_assignee["message"]
    assert "Working on it now" in to_creator["message"]
    assert len(_inbox(desk, desk.assignee)) == assignee_before + 1
    assert len(_inbox(desk, desk.creator)) == creator_before + 1


def test_a_long_comment_is_shortened_in_the_notification(desk: Desk) -> None:
    ticket = desk.assigned()

    _comment(desk, desk.creator, ticket, "word " * 100)

    message = _inbox(desk, desk.assignee)[0]["message"]
    assert message.endswith('…"')
    assert len(message) < 160


def test_an_admin_comment_tells_creator_and_assignee(desk: Desk) -> None:
    ticket = desk.assigned()
    creator_before = len(_inbox(desk, desk.creator))
    assignee_before = len(_inbox(desk, desk.assignee))

    _comment(desk, desk.admin, ticket, "Please prioritise")

    assert len(_inbox(desk, desk.creator)) == creator_before + 1
    assert len(_inbox(desk, desk.assignee)) == assignee_before + 1


def test_a_comment_on_an_unassigned_ticket_reaches_the_admins(
    desk: Desk,
) -> None:
    ticket = desk.ticket()
    before = len(_inbox(desk, desk.admin))

    _comment(desk, desk.creator, ticket, "This is urgent")

    newest = _inbox(desk, desk.admin)[0]
    assert newest["type"] == "comment"
    assert len(_inbox(desk, desk.admin)) == before + 1


def test_an_admin_comment_on_an_unassigned_ticket_tells_the_creator(
    desk: Desk,
) -> None:
    ticket = desk.ticket()
    admin_before = len(_inbox(desk, desk.admin))

    _comment(desk, desk.admin, ticket, "Looking at it")

    assert _types(_inbox(desk, desk.creator)) == ["comment"]
    assert len(_inbox(desk, desk.admin)) == admin_before


def test_editing_and_deleting_comments_and_tickets_are_silent(
    desk: Desk,
) -> None:
    ticket = desk.assigned()
    cid = _comment(desk, desk.creator, ticket, "first").json()["data"]["id"]
    before = len(_inbox(desk, desk.assignee))

    desk.client.patch(
        f"{TICKETS}/{ticket}/comments/{cid}",
        json={"body": "edited"},
        headers=desk.creator,
    )
    desk.client.patch(
        f"{TICKETS}/{ticket}", json={"title": "New title"}, headers=desk.creator
    )
    desk.client.delete(
        f"{TICKETS}/{ticket}/comments/{cid}", headers=desk.creator
    )

    assert len(_inbox(desk, desk.assignee)) == before


def test_a_rejected_comment_notifies_nobody(desk: Desk) -> None:
    ticket = desk.assigned()
    before = len(_inbox(desk, desk.assignee))

    assert _comment(desk, desk.creator, ticket, "   ").status_code == 422
    assert _comment(desk, desk.other, ticket, "hi").status_code == 404

    assert len(_inbox(desk, desk.assignee)) == before


# --- reading your notifications ----------------------------------------


def test_list_is_newest_first_with_counts(desk: Desk) -> None:
    ticket = desk.assigned()
    _comment(desk, desk.assignee, ticket, "On it")

    res = desk.client.get(NOTIFICATIONS, headers=desk.creator)

    data = res.json()["data"]
    assert [n["type"] for n in data["notifications"]] == ["comment", "assigned"]
    assert data["total"] == 2
    assert data["unread"] == 2
    assert set(data["notifications"][0]) == {
        "id",
        "type",
        "message",
        "ticket_id",
        "actor",
        "created_at",
        "read",
    }


def test_you_only_see_your_own_notifications(desk: Desk) -> None:
    desk.assigned()

    assert _inbox(desk, desk.other) == []
    assert len(_inbox(desk, desk.creator)) == 1
    assert len(_inbox(desk, desk.assignee)) == 1


def test_list_can_be_filtered_and_paged(desk: Desk) -> None:
    ticket = desk.assigned()
    for n in range(3):
        _comment(desk, desk.assignee, ticket, f"note {n}")
    first = _inbox(desk, desk.creator)[-1]["id"]
    desk.client.post(
        f"{NOTIFICATIONS}/read", json={"ids": [first]}, headers=desk.creator
    )

    unread = _inbox(desk, desk.creator, "?unread=true")
    page = desk.client.get(
        f"{NOTIFICATIONS}?limit=2&offset=1", headers=desk.creator
    )

    assert len(unread) == 3
    assert all(n["read"] is False for n in unread)
    assert len(page.json()["data"]["notifications"]) == 2
    assert page.json()["data"]["total"] == 4
    for query in ("?limit=0", "?limit=101", "?offset=-1", "?unread=maybe"):
        bad = desk.client.get(f"{NOTIFICATIONS}{query}", headers=desk.creator)
        assert bad.status_code == 422, query


def test_unread_count(desk: Desk) -> None:
    ticket = desk.assigned()
    assert _unread(desk, desk.creator) == 1

    _comment(desk, desk.assignee, ticket, "hello")

    assert _unread(desk, desk.creator) == 2
    assert _unread(desk, desk.other) == 0


def test_mark_some_notifications_read(desk: Desk) -> None:
    ticket = desk.assigned()
    _comment(desk, desk.assignee, ticket, "hello")
    newest, oldest = _inbox(desk, desk.creator)

    res = desk.client.post(
        f"{NOTIFICATIONS}/read",
        json={"ids": [oldest["id"]]},
        headers=desk.creator,
    )

    assert res.json()["data"] == {"marked": 1, "unread": 1}
    items = {n["id"]: n["read"] for n in _inbox(desk, desk.creator)}
    assert items == {oldest["id"]: True, newest["id"]: False}


def test_mark_everything_read(desk: Desk) -> None:
    ticket = desk.assigned()
    _comment(desk, desk.assignee, ticket, "hello")

    res = desk.client.post(
        f"{NOTIFICATIONS}/read", json={"all": True}, headers=desk.creator
    )

    assert res.json()["data"] == {"marked": 2, "unread": 0}
    assert _unread(desk, desk.creator) == 0
    again = desk.client.post(
        f"{NOTIFICATIONS}/read", json={"all": True}, headers=desk.creator
    )
    assert again.json()["data"]["marked"] == 0  # nothing left to mark


def test_you_cannot_mark_someone_elses_notifications(desk: Desk) -> None:
    desk.assigned()
    theirs = _inbox(desk, desk.assignee)[0]["id"]

    res = desk.client.post(
        f"{NOTIFICATIONS}/read", json={"ids": [theirs]}, headers=desk.creator
    )
    everything = desk.client.post(
        f"{NOTIFICATIONS}/read", json={"all": True}, headers=desk.other
    )

    assert res.json()["data"]["marked"] == 0
    assert everything.json()["data"]["marked"] == 0
    assert _unread(desk, desk.assignee) == 1  # untouched


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"ids": []},
        {"all": False},
        {"ids": [1], "all": True},
        {"ids": ["a"]},
        {"ids": list(range(1, 102))},
        {"ids": None, "all": False},
    ],
)
def test_mark_read_validation(desk: Desk, body: dict[str, Any]) -> None:
    res = desk.client.post(
        f"{NOTIFICATIONS}/read", json=body, headers=desk.creator
    )

    assert res.status_code == 422


def test_notifications_need_login(desk: Desk) -> None:
    assert desk.client.get(NOTIFICATIONS).status_code == 401
    assert desk.client.get(f"{NOTIFICATIONS}/unread-count").status_code == 401
    anonymous = desk.client.post(f"{NOTIFICATIONS}/read", json={"all": True})
    assert anonymous.status_code == 401


# --- who am I ----------------------------------------------------------


def test_me_tells_the_app_who_is_logged_in(desk: Desk) -> None:
    admin = desk.client.get("/api/auth/me", headers=desk.admin).json()["data"]
    customer = desk.client.get("/api/auth/me", headers=desk.creator).json()[
        "data"
    ]

    assert admin == {
        "id": desk.admin_id,
        "name": "Test",
        "email": "admin@example.com",
        "role": "admin",
    }
    assert customer["role"] == "customer"
    assert "password" not in str(customer)
    assert desk.client.get("/api/auth/me").status_code == 401
