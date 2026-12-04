import logging
import os
from typing import Any

import requests

from app.logging_config import setup_logging

"""
Utility functions for API responses.
"""
setup_logging()

logger = logging.getLogger("app")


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


def get_azure_ad_token() -> str:
    """Get a Key Vault access token (client-credentials flow)."""
    tenant_id = os.getenv("AZURE_TENANT_ID")
    client_id = os.getenv("AZURE_CLIENT_ID")
    client_secret = os.getenv("AZURE_CLIENT_SECRET")
    url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/token"
    data = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "resource": "https://vault.azure.net",
    }
    response = requests.post(url, data=data, timeout=10)
    if response.status_code != 200:
        logger.error(f"Failed to obtain Azure AD token: {response.text}")
        return ""
    return str(response.json().get("access_token", ""))


def read_keyVault(secname: str) -> str:  # noqa: N802
    vault_name = os.getenv("AZURE_KEY_VAULT_NAME")
    access_token = get_azure_ad_token()
    if not access_token:
        return ""
    secname = secname.replace("_", "-")
    url = f"https://{vault_name}.vault.azure.net/secrets/{secname}?api-version=7.3"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}",
    }
    response = requests.get(url, headers=headers, timeout=10)
    if response.status_code == 200:
        return str(response.json().get("value", ""))
    else:
        logger.error(
            f"Failed to read secret {secname} from Key Vault: {response.text}"
        )
        return ""
