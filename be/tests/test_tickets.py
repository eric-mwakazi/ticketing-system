from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from app.database import add_missing_columns
from tests.conftest import Desk, register
from tests.helpers import (
    TICKETS,
    Headers,
    assign_ticket,
    create_ticket,
    get_ticket,
    set_status,
    ticket_status,
)

Client = TestClient


def _upload(client: Client, headers: Headers, name: str = "a.png") -> str:
    res = client.post(
        "/api/files/postfile",
        files={"file": (name, b"data", "image/png")},
        headers=headers,
    )
    assert res.status_code == 201, res.text
    return str(res.json()["data"]["url"])


# --- creating a ticket ------------------------------------------------


def test_new_ticket_is_pending_and_unassigned(desk: Desk) -> None:
    res = create_ticket(desk.client, desk.creator, title="  Printer  ")

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["title"] == "Printer"
    assert data["description"] == "It jams"
    assert data["status"] == "pending"
    assert data["created_by"]["id"] == desk.creator_id
    assert data["assigned_to"] is None
    assert data["team"] is None
    assert data["attachments"] == []
    assert data["closed_at"] is None
    assert [h["to_status"] for h in data["history"]] == ["pending"]
    assert data["history"][0]["from_status"] is None


def test_any_logged_in_user_can_file_a_ticket(desk: Desk) -> None:
    for headers in (desk.creator, desk.assignee, desk.admin):
        assert create_ticket(desk.client, headers).status_code == 201


def test_creating_a_ticket_needs_login(desk: Desk) -> None:
    assert create_ticket(desk.client, None).status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": "x"},
        {"description": "x"},
        {"title": "", "description": "x"},
        {"title": "   ", "description": "x"},
        {"title": "x", "description": " "},
        {"title": "t" * 201, "description": "x"},
        {"title": "x", "description": "d" * 10001},
        {"title": "x", "description": "x", "attachments": "not-a-list"},
        {"title": "x", "description": "x", "attachments": [""]},
        {"title": "x", "description": "x", "attachments": ["u"] * 11},
    ],
)
def test_ticket_validation(desk: Desk, body: dict[str, Any]) -> None:
    res = desk.client.post(TICKETS, json=body, headers=desk.creator)

    assert res.status_code == 422
    assert res.json()["status"] == "error"


def test_ticket_can_carry_s3_attachments(desk: Desk, s3: Any) -> None:
    first = _upload(desk.client, desk.creator, "a.png")
    second = _upload(desk.client, desk.creator, "b.png")

    res = create_ticket(
        desk.client,
        desk.creator,
        attachments=[first, second, first, f"{second}?X-Amz-Signature=old"],
    )

    assert res.status_code == 201
    assert res.json()["data"]["attachments"] == [first, second]  # clean, unique


def test_attachments_must_be_your_own_uploads(desk: Desk, s3: Any) -> None:
    theirs = _upload(desk.client, desk.other)

    res = create_ticket(desk.client, desk.creator, attachments=[theirs])

    assert res.status_code == 422
    assert "you uploaded" in res.json()["message"]


def test_attachments_must_be_files_from_this_api(desk: Desk, s3: Any) -> None:
    for url in ("https://evil.example.com/1/a.png", "not a url"):
        res = create_ticket(desk.client, desk.creator, attachments=[url])
        assert res.status_code == 422, url
    nothing_saved = desk.client.get(TICKETS, headers=desk.creator)
    assert nothing_saved.json()["data"]["total"] == 0


def test_attachments_need_storage_but_plain_tickets_do_not(desk: Desk) -> None:
    url = "https://b.s3.eu-west-1.amazonaws.com/1/a.png"

    with_files = create_ticket(desk.client, desk.creator, attachments=[url])
    without = create_ticket(desk.client, desk.creator)

    assert with_files.status_code == 503
    assert without.status_code == 201


# --- seeing tickets ---------------------------------------------------


def test_only_creator_assignee_and_admin_can_see_a_ticket(desk: Desk) -> None:
    ticket = desk.assigned()

    assert get_ticket(desk.client, desk.creator, ticket).status_code == 200
    assert get_ticket(desk.client, desk.assignee, ticket).status_code == 200
    assert get_ticket(desk.client, desk.admin, ticket).status_code == 200
    hidden = get_ticket(desk.client, desk.other, ticket)
    assert hidden.status_code == 404
    assert hidden.json()["message"] == "Ticket not found"
    assert get_ticket(desk.client, None, ticket).status_code == 401
    assert get_ticket(desk.client, desk.admin, 9999).status_code == 404


def test_unassigned_ticket_is_not_visible_to_support(desk: Desk) -> None:
    ticket = desk.ticket()

    assert get_ticket(desk.client, desk.assignee, ticket).status_code == 404


def test_list_shows_only_my_tickets_and_admin_sees_all(desk: Desk) -> None:
    mine = desk.ticket()
    desk.client.post(
        TICKETS,
        json={"title": "Theirs", "description": "x"},
        headers=desk.other,
    )

    def ids(headers: Headers) -> list[int]:
        res = desk.client.get(TICKETS, headers=headers)
        return [t["id"] for t in res.json()["data"]["tickets"]]

    assert ids(desk.creator) == [mine]
    assert len(ids(desk.other)) == 1
    assert len(ids(desk.admin)) == 2
    assert ids(desk.assignee) == []  # nothing assigned yet


def test_assignee_sees_tickets_assigned_to_them(desk: Desk) -> None:
    ticket = desk.assigned()

    res = desk.client.get(TICKETS, headers=desk.assignee)

    assert [t["id"] for t in res.json()["data"]["tickets"]] == [ticket]


def test_list_filters_and_paging(desk: Desk) -> None:
    first = desk.assigned()
    second = desk.ticket()
    third = desk.ticket()

    def ids(query: str) -> list[int]:
        res = desk.client.get(f"{TICKETS}?{query}", headers=desk.admin)
        assert res.status_code == 200, query
        return [t["id"] for t in res.json()["data"]["tickets"]]

    assert ids("") == [third, second, first]  # newest first
    assert ids("status=pending") == [third, second]
    assert ids("status=todo") == [first]
    assert ids(f"team_id={desk.team_id}") == [first]
    assert ids(f"assigned_to_id={desk.assignee_id}") == [first]
    assert ids("limit=1") == [third]
    assert ids("limit=1&offset=2") == [first]
    page = desk.client.get(f"{TICKETS}?limit=1", headers=desk.admin)
    assert page.json()["data"]["total"] == 3


def test_admin_can_filter_by_who_raised_the_ticket(desk: Desk) -> None:
    mine = desk.ticket()
    res = create_ticket(desk.client, desk.other)
    theirs = int(res.json()["data"]["id"])

    def ids(query: str) -> list[int]:
        res = desk.client.get(f"{TICKETS}?{query}", headers=desk.admin)
        assert res.status_code == 200, query
        return [t["id"] for t in res.json()["data"]["tickets"]]

    assert ids(f"created_by_id={desk.creator_id}") == [mine]
    assert ids(f"created_by_id={desk.other_id}") == [theirs]
    assert ids(f"created_by_id={desk.admin_id}") == []
    # Filters narrow what you may see; they never widen it.
    res = desk.client.get(
        f"{TICKETS}?created_by_id={desk.other_id}", headers=desk.creator
    )
    assert res.json()["data"]["tickets"] == []


def test_list_rejects_bad_filters(desk: Desk) -> None:
    for query in ("status=gone", "limit=0", "limit=201", "offset=-1"):
        res = desk.client.get(f"{TICKETS}?{query}", headers=desk.admin)
        assert res.status_code == 422, query


# --- assigning --------------------------------------------------------


def test_admin_assigns_a_pending_ticket_and_it_becomes_todo(desk: Desk) -> None:
    ticket = desk.ticket()

    res = assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.assignee_id
    )

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "todo"
    assert data["team"]["name"] == "backend"
    assert data["assigned_to"]["id"] == desk.assignee_id
    assert [h["to_status"] for h in data["history"]] == ["pending", "todo"]
    assert data["history"][1]["changed_by_id"] == desk.admin_id


def test_only_admin_can_assign(desk: Desk) -> None:
    ticket = desk.ticket()

    for headers in (desk.creator, desk.assignee, desk.other):
        res = assign_ticket(
            desk.client, headers, ticket, desk.team_id, desk.assignee_id
        )
        assert res.status_code == 403
    anonymous = assign_ticket(
        desk.client, None, ticket, desk.team_id, desk.assignee_id
    )
    assert anonymous.status_code == 401
    assert ticket_status(desk.client, desk.creator, ticket) == "pending"


def test_assignee_must_belong_to_the_team(desk: Desk) -> None:
    ticket = desk.ticket()
    marketing = next(
        t["id"]
        for t in desk.client.get("/api/teams", headers=desk.admin).json()[
            "data"
        ]
        if t["name"] == "marketing"
    )

    wrong_team = assign_ticket(
        desk.client, desk.admin, ticket, marketing, desk.assignee_id
    )
    not_member = assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.other_id
    )

    assert wrong_team.status_code == 409
    assert not_member.status_code == 409
    assert "not a member" in not_member.json()["message"]
    assert ticket_status(desk.client, desk.creator, ticket) == "pending"


def test_ticket_cannot_go_to_an_inactive_team(desk: Desk) -> None:
    ticket = desk.ticket()
    desk.client.delete(f"/api/teams/{desk.team_id}", headers=desk.admin)

    res = assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.assignee_id
    )

    assert res.status_code == 409
    assert "active team" in res.json()["message"]


def test_assign_unknown_ticket_team_or_user_returns_404(desk: Desk) -> None:
    ticket = desk.ticket()
    args = (desk.client, desk.admin)

    assert (
        assign_ticket(*args, 9999, desk.team_id, desk.assignee_id).status_code
        == 404
    )
    assert (
        assign_ticket(*args, ticket, 9999, desk.assignee_id).status_code == 404
    )
    assert assign_ticket(*args, ticket, desk.team_id, 9999).status_code == 404


def test_assign_needs_both_team_and_user(desk: Desk) -> None:
    ticket = desk.ticket()

    res = desk.client.patch(
        f"{TICKETS}/{ticket}/assignment",
        json={"team_id": desk.team_id},
        headers=desk.admin,
    )

    assert res.status_code == 422


def test_reassigning_keeps_the_current_status(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.assignee, ticket, "in_progress")
    joined = desk.client.post(
        f"/api/users/{desk.other_id}/teams",
        json={"team_ids": [desk.team_id]},
        headers=desk.admin,
    )
    assert joined.status_code == 200

    res = assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.other_id
    )

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "in_progress"
    assert res.json()["data"]["assigned_to"]["id"] == desk.other_id
    assert get_ticket(desk.client, desk.assignee, ticket).status_code == 404


def test_closed_ticket_cannot_be_reassigned(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.creator, ticket, "closed")

    res = assign_ticket(
        desk.client, desk.admin, ticket, desk.team_id, desk.assignee_id
    )

    assert res.status_code == 409
    assert res.json()["message"] == "Ticket is closed"


# --- moving a ticket through its statuses -----------------------------


def test_full_life_of_a_ticket(desk: Desk) -> None:
    ticket = desk.assigned()

    started = set_status(desk.client, desk.assignee, ticket, "in_progress")
    review = set_status(desk.client, desk.assignee, ticket, "in_review")
    closed = set_status(desk.client, desk.creator, ticket, "closed")

    assert started.json()["data"]["status"] == "in_progress"
    assert review.json()["data"]["status"] == "in_review"
    data = closed.json()["data"]
    assert data["status"] == "closed"
    assert data["closed_at"] is not None
    assert [h["to_status"] for h in data["history"]] == [
        "pending",
        "todo",
        "in_progress",
        "in_review",
        "closed",
    ]


def test_only_the_creator_can_close_a_ticket(desk: Desk) -> None:
    ticket = desk.assigned()

    for headers in (desk.assignee, desk.admin):  # not even an admin
        res = set_status(desk.client, headers, ticket, "closed")
        assert res.status_code == 403
        assert "created the ticket" in res.json()["message"]
    assert (
        set_status(desk.client, desk.other, ticket, "closed").status_code == 404
    )
    assert ticket_status(desk.client, desk.admin, ticket) == "todo"
    assert (
        set_status(desk.client, desk.creator, ticket, "closed").status_code
        == 200
    )


def test_creator_can_close_a_ticket_at_any_open_stage(desk: Desk) -> None:
    pending = desk.ticket()
    in_progress = desk.assigned()
    set_status(desk.client, desk.assignee, in_progress, "in_progress")

    assert (
        set_status(desk.client, desk.creator, pending, "closed").status_code
        == 200
    )
    closed = set_status(desk.client, desk.creator, in_progress, "closed")
    assert closed.status_code == 200


def test_a_closed_ticket_cannot_change(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.creator, ticket, "closed")

    for status in ("in_progress", "closed", "todo"):
        res = set_status(desk.client, desk.creator, ticket, status)
        assert res.status_code == 409, status
        assert res.json()["message"] == "Ticket is closed"


def test_pending_ticket_must_be_assigned_before_it_moves(desk: Desk) -> None:
    ticket = desk.ticket()

    res = set_status(desk.client, desk.admin, ticket, "in_progress")

    assert res.status_code == 409
    assert "Assign the ticket" in res.json()["message"]


def test_statuses_cannot_be_skipped_or_reversed(desk: Desk) -> None:
    ticket = desk.assigned()

    skip = set_status(desk.client, desk.assignee, ticket, "in_review")
    back_to_pending = set_status(desk.client, desk.admin, ticket, "pending")
    same = set_status(desk.client, desk.assignee, ticket, "todo")

    assert skip.status_code == 409
    assert back_to_pending.status_code == 409
    assert same.status_code == 409
    assert "already todo" in same.json()["message"]
    assert ticket_status(desk.client, desk.admin, ticket) == "todo"


def test_only_assignee_or_admin_moves_a_ticket_forward(desk: Desk) -> None:
    ticket = desk.assigned()

    by_creator = set_status(desk.client, desk.creator, ticket, "in_progress")
    by_other = set_status(desk.client, desk.other, ticket, "in_progress")
    by_admin = set_status(desk.client, desk.admin, ticket, "in_progress")

    assert by_creator.status_code == 403
    assert by_other.status_code == 404
    assert by_admin.status_code == 200


def test_creator_can_send_a_reviewed_ticket_back(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.assignee, ticket, "in_progress")
    set_status(desk.client, desk.assignee, ticket, "in_review")

    res = set_status(desk.client, desk.creator, ticket, "in_progress")

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "in_progress"


def test_invalid_status_is_rejected(desk: Desk) -> None:
    ticket = desk.assigned()

    for status in ("done", "", None, 5):
        res = set_status(desk.client, desk.assignee, ticket, status)
        assert res.status_code == 422, status
    missing = desk.client.patch(
        f"{TICKETS}/{ticket}/status", json={}, headers=desk.assignee
    )
    assert missing.status_code == 422


def test_status_accepts_friendly_spellings(desk: Desk) -> None:
    ticket = desk.assigned()

    started = set_status(desk.client, desk.assignee, ticket, "In Progress")
    review = set_status(desk.client, desk.assignee, ticket, " IN-REVIEW ")

    assert started.status_code == 200
    assert review.json()["data"]["status"] == "in_review"


def test_status_change_needs_login_and_a_real_ticket(desk: Desk) -> None:
    ticket = desk.assigned()

    assert (
        set_status(desk.client, None, ticket, "in_progress").status_code == 401
    )
    assert (
        set_status(desk.client, desk.admin, 9999, "closed").status_code == 404
    )


# --- ticket attachments and file access -------------------------------


def test_assignee_with_a_custom_role_can_open_ticket_attachments(
    desk: Desk, s3: Any
) -> None:
    client = desk.client
    client.post("/api/roles", json={"name": "intern"}, headers=desk.admin)
    intern = register(client, "intern@example.com")
    intern_id = client.post(
        "/api/users/getuserbyemail",
        json={"email": "intern@example.com"},
        headers=desk.admin,
    ).json()["data"]["id"]
    client.patch(
        f"/api/users/{intern_id}/role",
        json={"role": "intern"},
        headers=desk.admin,
    )
    client.post(
        f"/api/users/{intern_id}/teams",
        json={"team_ids": [desk.team_id]},
        headers=desk.admin,
    )
    url = _upload(client, desk.creator)
    ticket = desk.ticket(attachments=[url])
    sas = "/api/files/getsaskey"

    before = client.post(sas, json={"url": url}, headers=intern)
    assign_ticket(client, desk.admin, ticket, desk.team_id, intern_id)
    after = client.post(sas, json={"url": url}, headers=intern)
    stranger = client.post(sas, json={"url": url}, headers=desk.other)

    assert before.status_code == 403  # a custom role is not staff
    assert after.status_code == 200  # but it is the assignee now
    assert stranger.status_code == 403


# --- upgrading an existing database -----------------------------------


def test_team_column_is_added_to_an_existing_tickets_table(
    tmp_path: Any,
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE tickets (id INTEGER PRIMARY KEY, "
                "title VARCHAR(200), "
                "description TEXT, status VARCHAR(20), created_by_id INTEGER, "
                "assigned_to_id INTEGER, created_at DATETIME, "
                "updated_at DATETIME, closed_at DATETIME)"
            )
        )

    add_missing_columns(engine)

    columns = {c["name"] for c in inspect(engine).get_columns("tickets")}
    assert "team_id" in columns
    engine.dispose()


# --- updating a ticket ------------------------------------------------


def _update(
    desk: Desk, headers: Headers | None, ticket_id: int, **body: Any
) -> Any:
    return desk.client.patch(
        f"{TICKETS}/{ticket_id}", json=body, headers=headers
    )


def test_creator_can_edit_title_and_description(desk: Desk) -> None:
    ticket = desk.ticket()

    res = _update(
        desk,
        desk.creator,
        ticket,
        title="  New title ",
        description="More detail",
    )

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["title"] == "New title"
    assert data["description"] == "More detail"
    assert data["status"] == "pending"  # editing does not move the ticket


def test_update_only_changes_the_fields_sent(desk: Desk) -> None:
    ticket = desk.ticket(title="Original", description="Original text")

    res = _update(desk, desk.creator, ticket, title="Changed")

    data = res.json()["data"]
    assert data["title"] == "Changed"
    assert data["description"] == "Original text"


def test_editing_keeps_status_and_assignment(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.assignee, ticket, "in_progress")

    res = _update(desk, desk.creator, ticket, description="Clarified")

    data = res.json()["data"]
    assert data["status"] == "in_progress"
    assert data["assigned_to"]["id"] == desk.assignee_id
    assert data["team"]["id"] == desk.team_id


def test_admin_can_edit_a_ticket_they_did_not_create(desk: Desk) -> None:
    ticket = desk.ticket()

    res = _update(desk, desk.admin, ticket, title="Edited by admin")

    assert res.status_code == 200
    assert res.json()["data"]["title"] == "Edited by admin"


def test_assignee_cannot_edit_ticket_content(desk: Desk) -> None:
    ticket = desk.assigned()

    res = _update(desk, desk.assignee, ticket, title="Hijacked")

    assert res.status_code == 403
    assert "creator or an admin" in res.json()["message"]
    assert (
        get_ticket(desk.client, desk.creator, ticket).json()["data"]["title"]
        == "Printer broken"
    )


def test_update_hides_tickets_from_strangers(desk: Desk) -> None:
    ticket = desk.assigned()

    assert _update(desk, desk.other, ticket, title="x").status_code == 404
    assert _update(desk, None, ticket, title="x").status_code == 401
    assert _update(desk, desk.admin, 9999, title="x").status_code == 404


def test_closed_ticket_cannot_be_edited(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.creator, ticket, "closed")

    content = _update(desk, desk.creator, ticket, title="Too late")
    assignment = _update(
        desk,
        desk.admin,
        ticket,
        team_id=desk.team_id,
        assigned_to_id=desk.assignee_id,
    )

    assert content.status_code == 409
    assert assignment.status_code == 409
    assert content.json()["message"] == "Ticket is closed"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": None},
        {"description": None},
        {"attachments": None},
        {"title": ""},
        {"title": "   "},
        {"description": " "},
        {"title": "t" * 201},
        {"description": "d" * 10001},
        {"attachments": "not-a-list"},
        {"attachments": ["u"] * 11},
        {"team_id": 1},
        {"assigned_to_id": 1},
        {"team_id": None, "assigned_to_id": None},
    ],
)
def test_update_validation(desk: Desk, body: dict[str, Any]) -> None:
    ticket = desk.ticket()

    res = desk.client.patch(
        f"{TICKETS}/{ticket}", json=body, headers=desk.admin
    )

    assert res.status_code == 422
    assert res.json()["status"] == "error"


# --- updating the assignment ------------------------------------------


def test_admin_can_assign_through_update(desk: Desk) -> None:
    ticket = desk.ticket()

    res = _update(
        desk,
        desk.admin,
        ticket,
        team_id=desk.team_id,
        assigned_to_id=desk.assignee_id,
        title="Triaged",
    )

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "todo"  # pending ticket moves once assigned
    assert data["team"]["name"] == "backend"
    assert data["assigned_to"]["id"] == desk.assignee_id
    assert data["title"] == "Triaged"
    assert [h["to_status"] for h in data["history"]] == ["pending", "todo"]


def test_only_an_admin_can_change_the_assignment(desk: Desk) -> None:
    ticket = desk.assigned()  # visible to the creator and the assignee
    desk.client.post(
        f"/api/users/{desk.other_id}/teams",
        json={"team_ids": [desk.team_id]},
        headers=desk.admin,
    )

    for headers in (desk.creator, desk.assignee):
        res = _update(
            desk,
            headers,
            ticket,
            team_id=desk.team_id,
            assigned_to_id=desk.other_id,
        )
        assert res.status_code == 403
        assert res.json()["message"] == "Only an admin can assign a ticket"
    data = get_ticket(desk.client, desk.admin, ticket).json()["data"]
    assert data["assigned_to"]["id"] == desk.assignee_id  # unchanged


def test_a_rejected_update_changes_nothing(desk: Desk) -> None:
    ticket = desk.ticket()

    not_admin = _update(
        desk,
        desk.creator,
        ticket,
        title="Sneaky",
        team_id=desk.team_id,
        assigned_to_id=desk.assignee_id,
    )
    not_member = _update(
        desk,
        desk.admin,
        ticket,
        title="Also sneaky",
        team_id=desk.team_id,
        assigned_to_id=desk.other_id,
    )

    assert not_admin.status_code == 403
    assert not_member.status_code == 409
    data = get_ticket(desk.client, desk.admin, ticket).json()["data"]
    assert data["title"] == "Printer broken"
    assert data["status"] == "pending"
    assert data["assigned_to"] is None


def test_update_assignment_rules_match_the_assignment_endpoint(
    desk: Desk,
) -> None:
    ticket = desk.ticket()

    no_team = _update(
        desk, desk.admin, ticket, team_id=9999, assigned_to_id=desk.assignee_id
    )
    no_user = _update(
        desk, desk.admin, ticket, team_id=desk.team_id, assigned_to_id=9999
    )
    desk.client.delete(f"/api/teams/{desk.team_id}", headers=desk.admin)
    inactive = _update(
        desk,
        desk.admin,
        ticket,
        team_id=desk.team_id,
        assigned_to_id=desk.assignee_id,
    )

    assert no_team.status_code == 404
    assert no_user.status_code == 404
    assert inactive.status_code == 409


def test_reassigning_through_update_keeps_the_status(desk: Desk) -> None:
    ticket = desk.assigned()
    set_status(desk.client, desk.assignee, ticket, "in_progress")
    desk.client.post(
        f"/api/users/{desk.other_id}/teams",
        json={"team_ids": [desk.team_id]},
        headers=desk.admin,
    )

    res = _update(
        desk,
        desk.admin,
        ticket,
        team_id=desk.team_id,
        assigned_to_id=desk.other_id,
    )

    assert res.json()["data"]["status"] == "in_progress"
    assert res.json()["data"]["assigned_to"]["id"] == desk.other_id


# --- updating attachments ---------------------------------------------


def _attachments(desk: Desk, ticket: int) -> list[str]:
    data = get_ticket(desk.client, desk.admin, ticket).json()["data"]
    return list(data["attachments"])


def test_attachments_can_be_replaced_added_and_removed(
    desk: Desk, s3: Any
) -> None:
    first = _upload(desk.client, desk.creator, "a.png")
    second = _upload(desk.client, desk.creator, "b.png")
    third = _upload(desk.client, desk.creator, "c.png")
    ticket = desk.ticket(attachments=[first, second])

    added = _update(
        desk, desk.creator, ticket, attachments=[first, second, third]
    )
    removed = _update(desk, desk.creator, ticket, attachments=[third, first])
    cleared = _update(desk, desk.creator, ticket, attachments=[])

    assert added.json()["data"]["attachments"] == [first, second, third]
    # attachments keep the order they were first attached in
    assert removed.json()["data"]["attachments"] == [first, third]
    assert cleared.json()["data"]["attachments"] == []


def test_kept_attachments_are_not_duplicated(desk: Desk, s3: Any) -> None:
    first = _upload(desk.client, desk.creator, "a.png")
    ticket = desk.ticket(attachments=[first])

    res = _update(
        desk,
        desk.creator,
        ticket,
        attachments=[first, f"{first}?X-Amz=old", first],
    )

    assert res.json()["data"]["attachments"] == [first]


def test_new_attachments_must_be_the_creators_uploads(
    desk: Desk, s3: Any
) -> None:
    mine = _upload(desk.client, desk.creator)
    theirs = _upload(desk.client, desk.other)
    admins = _upload(desk.client, desk.admin)
    ticket = desk.ticket()

    by_creator = _update(desk, desk.creator, ticket, attachments=[theirs])
    by_admin = _update(desk, desk.admin, ticket, attachments=[admins])
    admin_ok = _update(desk, desk.admin, ticket, attachments=[mine])

    assert by_creator.status_code == 422
    assert by_admin.status_code == 422
    assert "creator uploaded" in by_admin.json()["message"]
    assert admin_ok.status_code == 200
    assert _attachments(desk, ticket) == [mine]


def test_bad_attachment_urls_change_nothing(desk: Desk, s3: Any) -> None:
    first = _upload(desk.client, desk.creator)
    ticket = desk.ticket(attachments=[first])

    res = _update(
        desk,
        desk.creator,
        ticket,
        title="Should not stick",
        attachments=[first, "https://evil.example.com/1/a.png"],
    )

    assert res.status_code == 422
    data = get_ticket(desk.client, desk.creator, ticket).json()["data"]
    assert data["title"] == "Printer broken"
    assert data["attachments"] == [first]


def test_new_attachments_need_storage_but_text_edits_do_not(desk: Desk) -> None:
    ticket = desk.ticket()

    files = _update(
        desk,
        desk.creator,
        ticket,
        attachments=["https://b.s3.eu-west-1.amazonaws.com/1/a.png"],
    )
    text_only = _update(desk, desk.creator, ticket, title="Fine")

    assert files.status_code == 503
    assert text_only.status_code == 200


# --- handing a ticket to someone when creating it ---------------------


def test_creator_can_assign_a_new_ticket_to_another_user(desk: Desk) -> None:
    res = create_ticket(
        desk.client, desk.creator, assigned_to_id=desk.assignee_id
    )

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["status"] == "todo"
    assert data["assigned_to"]["id"] == desk.assignee_id
    assert data["team"] is None
    assert [h["to_status"] for h in data["history"]] == ["pending", "todo"]
    assert data["history"][1]["changed_by_id"] == desk.creator_id
    # The assignee can see it and move it forward.
    ticket_id = data["id"]
    assert (
        desk.client.get(
            f"/api/tickets/{ticket_id}", headers=desk.assignee
        ).status_code
        == 200
    )
    moved = set_status(desk.client, desk.assignee, ticket_id, "in_progress")
    assert moved.status_code == 200


def test_unsure_creator_can_assign_straight_to_an_admin(desk: Desk) -> None:
    res = create_ticket(desk.client, desk.creator, assigned_to_id=desk.admin_id)

    assert res.status_code == 201
    assert res.json()["data"]["assigned_to"]["id"] == desk.admin_id
    unread = desk.client.get("/api/notifications", headers=desk.admin).json()
    types = [n["type"] for n in unread["data"]["notifications"]]
    # The admin gets one "assigned to you" notice, not a second "new ticket".
    assert types == ["assigned_to_you"]


def test_other_admins_still_hear_about_a_ticket_given_to_someone(
    desk: Desk,
) -> None:
    create_ticket(desk.client, desk.creator, assigned_to_id=desk.assignee_id)

    admin_types = [
        n["type"]
        for n in desk.client.get(
            "/api/notifications", headers=desk.admin
        ).json()["data"]["notifications"]
    ]
    assignee_types = [
        n["type"]
        for n in desk.client.get(
            "/api/notifications", headers=desk.assignee
        ).json()["data"]["notifications"]
    ]
    assert admin_types == ["new_ticket"]
    assert assignee_types == ["assigned_to_you"]


def test_cannot_assign_a_new_ticket_to_yourself_or_a_bad_user(
    desk: Desk,
) -> None:
    mine = create_ticket(
        desk.client, desk.creator, assigned_to_id=desk.creator_id
    )
    assert mine.status_code == 422
    assert (
        create_ticket(
            desk.client, desk.creator, assigned_to_id=9999
        ).status_code
        == 404
    )
    assert (
        create_ticket(desk.client, desk.creator, assigned_to_id=0).status_code
        == 422
    )
    # A rejected request creates nothing.
    listing = desk.client.get("/api/tickets", headers=desk.creator).json()
    assert listing["data"]["total"] == 0


def test_cannot_assign_a_new_ticket_to_a_disabled_user(desk: Desk) -> None:
    off = desk.client.patch(
        f"/api/users/{desk.other_id}/status",
        json={"status": "disabled"},
        headers=desk.admin,
    )
    assert off.status_code == 200, off.text

    res = create_ticket(desk.client, desk.creator, assigned_to_id=desk.other_id)

    assert res.status_code == 409


def test_assignable_users_list_hides_emails_and_yourself(desk: Desk) -> None:
    res = desk.client.get("/api/users/assignable", headers=desk.creator)

    assert res.status_code == 200
    users = res.json()["data"]["users"]
    ids = [u["id"] for u in users]
    assert desk.creator_id not in ids
    assert {desk.assignee_id, desk.other_id, desk.admin_id} <= set(ids)
    assert users[0]["id"] == desk.admin_id  # admins first
    assert all(set(u) == {"id", "name", "role"} for u in users)
    assert desk.client.get("/api/users/assignable").status_code == 401
