"""Small request helpers shared by the ticket and comment tests."""

from typing import Any

from fastapi.testclient import TestClient

Headers = dict[str, str]
TICKETS = "/api/tickets"


def create_ticket(
    client: TestClient, headers: Headers | None, **extra: Any
) -> Any:
    body = {"title": "Printer broken", "description": "It jams", **extra}
    return client.post(TICKETS, json=body, headers=headers)


def assign_ticket(
    client: TestClient,
    headers: Headers | None,
    ticket_id: int,
    team_id: int,
    user_id: int,
) -> Any:
    return client.patch(
        f"{TICKETS}/{ticket_id}/assignment",
        json={"team_id": team_id, "assigned_to_id": user_id},
        headers=headers,
    )


def set_status(
    client: TestClient, headers: Headers | None, ticket_id: int, status: Any
) -> Any:
    return client.patch(
        f"{TICKETS}/{ticket_id}/status",
        json={"status": status},
        headers=headers,
    )


def get_ticket(
    client: TestClient, headers: Headers | None, ticket_id: int
) -> Any:
    return client.get(f"{TICKETS}/{ticket_id}", headers=headers)


def ticket_status(client: TestClient, headers: Headers, ticket_id: int) -> str:
    res = get_ticket(client, headers, ticket_id)
    return str(res.json()["data"]["status"])
