from typing import Any

SUCCESS_CODE = 200

def resp(
    code: int, status: str, message: str, data: Any = None
) -> dict[str, Any]:
    response: dict[str, Any] = {
        "code": code,
        "status": status,
        "message": message,
    }
    if data is not None:
        response["data"] = data
    return response
