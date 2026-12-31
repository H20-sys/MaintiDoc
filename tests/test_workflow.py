import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

import src.workflow as module
from src.workflow import MaintenanceWorkflow


@pytest.fixture
def services(monkeypatch):

    equipment = {
        "equipment_id": "EQ001",
        "name": "Pompe hydraulique",
        "location": "Atelier A"
    }

    monkeypatch.setattr(
        module,
        "get_equipment",
        lambda equipment_id: (
            equipment if equipment_id == "EQ001"
            else None
        )
    )

    token_generator = Mock(
        return_value="fake-test-token"
    )

    monkeypatch.setattr(
        module,
        "generate_approval_token",
        token_generator
    )

    client = Mock()

    client.create_ticket = AsyncMock(
        return_value={
            "success": True,
            "ticket": {
                "id": 1,
                "status": "OPEN"
            }
        }
    )

    monkeypatch.setattr(
        module,
        "MaintenanceMCPClient",
        lambda: client
    )

    return token_generator, client


def test_workflow_interrupt(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        thread_id, result = await workflow.start(
            "EQ001",
            "Controle pompe",
            "Verification hydraulique"
        )

        assert thread_id
        assert result.get("__interrupt__")
        assert result["status"] == "APPROVAL_REQUIRED"

        token_generator.assert_not_called()
        client.create_ticket.assert_not_awaited()

    asyncio.run(scenario())


def test_workflow_rejected(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        thread_id, _ = await workflow.start(
            "EQ001",
            "Controle pompe",
            "Verification hydraulique"
        )

        result = await workflow.resume(
            thread_id, False
        )

        assert result["status"] == "CANCELLED"

        token_generator.assert_not_called()
        client.create_ticket.assert_not_awaited()

    asyncio.run(scenario())


def test_workflow_approved(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        thread_id, _ = await workflow.start(
            "EQ001",
            "Controle pompe",
            "Verification hydraulique"
        )

        result = await workflow.resume(
            thread_id, True
        )

        assert result["status"] == "COMPLETED"
        assert result["result"]["success"] is True

        token_generator.assert_called_once_with(
            user_id="technicien_demo",
            equipment_id="EQ001",
            title="Controle pompe",
            description="Verification hydraulique",
            approved=True
        )

        client.create_ticket.assert_awaited_once_with(
            equipment_id="EQ001",
            title="Controle pompe",
            description="Verification hydraulique",
            approval_token="fake-test-token"
        )

        assert "approval_token" not in result

    asyncio.run(scenario())


def test_unknown_equipment(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        _, result = await workflow.start(
            "EQ999",
            "Controle",
            "Verification"
        )

        assert result["status"] == "ERROR"
        assert result["error"] == "Equipement introuvable"
        assert not result.get("__interrupt__")

        token_generator.assert_not_called()
        client.create_ticket.assert_not_awaited()

    asyncio.run(scenario())


def test_empty_title(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        _, result = await workflow.start(
            "EQ001",
            "",
            "Verification"
        )

        assert result["status"] == "ERROR"
        assert not result.get("__interrupt__")

        token_generator.assert_not_called()
        client.create_ticket.assert_not_awaited()

    asyncio.run(scenario())


def test_duplicate_resume(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        thread_id, _ = await workflow.start(
            "EQ001",
            "Controle pompe",
            "Verification hydraulique"
        )

        await workflow.resume(thread_id, True)

        with pytest.raises(ValueError):
            await workflow.resume(thread_id, True)

        token_generator.assert_called_once()
        client.create_ticket.assert_awaited_once()

    asyncio.run(scenario())


def test_invalid_decision(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        thread_id, _ = await workflow.start(
            "EQ001",
            "Controle pompe",
            "Verification hydraulique"
        )

        with pytest.raises(ValueError):
            await workflow.resume(thread_id, "oui")

        token_generator.assert_not_called()
        client.create_ticket.assert_not_awaited()

    asyncio.run(scenario())


def test_concurrent_resume(services):

    token_generator, client = services

    async def scenario():

        workflow = MaintenanceWorkflow()

        thread_id, _ = await workflow.start(
            "EQ001",
            "Controle pompe",
            "Verification hydraulique"
        )

        results = await asyncio.gather(
            workflow.resume(thread_id, True),
            workflow.resume(thread_id, True),
            return_exceptions=True
        )

        completed = [
            result for result in results
            if isinstance(result, dict)
            and result.get("status") == "COMPLETED"
        ]

        rejected = [
            result for result in results
            if isinstance(result, ValueError)
        ]

        assert len(completed) == 1
        assert len(rejected) == 1

        token_generator.assert_called_once()
        client.create_ticket.assert_awaited_once()

    asyncio.run(scenario())
