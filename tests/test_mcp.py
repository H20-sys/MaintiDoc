
import asyncio
import secrets

import pytest

from src.maintenance_db import get_connection
from src.mcp_client import MaintenanceMCPClient

from src.security import (
    generate_approval_token,
    create_approved_ticket,
    hash_token
)


USER_ID = "technicien_demo"
EQUIPMENT_ID = "EQ001"


@pytest.fixture
def draft():

    title = "TEST-MCP-" + secrets.token_hex(8)

    description = "Verification hydraulique de test"

    yield {
        "equipment_id": EQUIPMENT_ID,
        "title": title,
        "description": description
    }

    # Nettoyage uniquement des tickets de ce test.
    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                DELETE FROM maintenance.tickets
                WHERE title = %s
                AND created_by = %s
            """, (title, USER_ID))


@pytest.fixture
def approval(draft):

    token = generate_approval_token(
        user_id=USER_ID,
        **draft,
        approved=True
    )

    yield token

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                DELETE FROM maintenance.approvals
                WHERE token_hash = %s
            """, (hash_token(token),))


def call_create(draft, token):

    client = MaintenanceMCPClient()

    return asyncio.run(
        client.create_ticket(
            **draft,
            approval_token=token
        )
    )


def test_mcp_tools():

    client = MaintenanceMCPClient()

    tools = asyncio.run(client.list_tools())

    names = {tool["name"] for tool in tools}

    assert {
        "get_equipment_history",
        "get_open_tickets",
        "create_ticket"
    }.issubset(names)


def test_equipment_history():

    client = MaintenanceMCPClient()

    result = asyncio.run(
        client.get_equipment_history(EQUIPMENT_ID)
    )

    assert result["success"] is True
    assert result["total_interventions"] >= 2


def test_unknown_equipment():

    client = MaintenanceMCPClient()

    result = asyncio.run(
        client.get_equipment_history("EQ999")
    )

    assert result["success"] is False


def test_without_human_approval(draft):

    with pytest.raises(PermissionError):

        generate_approval_token(
            user_id=USER_ID,
            **draft,
            approved=False
        )


def test_missing_token(draft):

    result = call_create(draft, "")

    assert result["success"] is False

    assert result["error"] == (
        "Validation humaine obligatoire"
    )


def test_invalid_token(draft):

    result = call_create(
        draft,
        secrets.token_urlsafe(32)
    )

    assert result["success"] is False
    assert result["error"] == "Jeton invalide"


def test_modified_content(draft, approval):

    modified = {
        **draft,
        "description": "Description modifiee"
    }

    result = call_create(modified, approval)

    assert result["success"] is False

    assert result["error"] == (
        "Contenu modifie apres approbation"
    )


def test_wrong_user(draft, approval):

    result = create_approved_ticket(
        user_id="autre_utilisateur",
        **draft,
        approval_token=approval
    )

    assert result["success"] is False

    assert result["error"] == (
        "Utilisateur non autorise"
    )


def test_wrong_equipment(draft, approval):

    modified = {
        **draft,
        "equipment_id": "EQ002"
    }

    result = call_create(modified, approval)

    assert result["success"] is False

    assert result["error"] == (
        "Equipement non autorise"
    )


def test_expired_token(draft, approval):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                UPDATE maintenance.approvals
                SET expires_at =
                    NOW() - INTERVAL '1 minute'
                WHERE token_hash = %s
            """, (hash_token(approval),))

    result = call_create(draft, approval)

    assert result["success"] is False
    assert result["error"] == "Jeton expire"


def test_approved_ticket(draft, approval):

    result = call_create(draft, approval)

    assert result["success"] is True

    assert result["ticket"]["status"] == "OPEN"

    assert result["ticket"]["created_by"] == USER_ID

    assert result["ticket"]["title"] == draft["title"]


def test_duplicate_ticket(draft, approval):

    first = call_create(draft, approval)

    second = call_create(draft, approval)

    assert first["success"] is True
    assert second["success"] is False
    assert second["error"] == "Jeton deja utilise"

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT COUNT(*)
                FROM maintenance.tickets
                WHERE idempotency_key = %s
            """, (hash_token(approval),))

            assert cursor.fetchone()[0] == 1
