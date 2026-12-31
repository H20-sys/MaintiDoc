
import asyncio
from threading import Lock
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver

from src.maintenance_db import get_equipment
from src.mcp_client import MaintenanceMCPClient

from src.security import (
    generate_approval_token,
    normalize_content
)


# Identite fictive du prototype local.
LOCAL_USER_ID = "technicien_demo"


# ==========================================
# 1. ETAT DU WORKFLOW
# ==========================================

class MaintenanceState(TypedDict, total=False):

    user_id: str

    equipment_id: str

    title: str

    description: str

    draft: dict

    approved: bool

    status: str

    result: dict

    error: str


# ==========================================
# 2. PREPARATION DU BROUILLON
# ==========================================

def prepare_draft(state: MaintenanceState):

    content = normalize_content(
        state["equipment_id"],
        state["title"],
        state["description"]
    )

    if not all(content.values()):

        return {
            "status": "ERROR",
            "error": "Contenu du ticket incomplet"
        }

    equipment = get_equipment(
        content["equipment_id"]
    )

    if equipment is None:

        return {
            "status": "ERROR",
            "error": "Equipement introuvable"
        }

    draft = {
        **content,
        "equipment_name": equipment["name"],
        "location": equipment["location"]
    }

    return {
        "draft": draft,
        "status": "APPROVAL_REQUIRED"
    }


# ==========================================
# 3. ROUTAGE APRES PREPARATION
# ==========================================

def route_after_draft(state: MaintenanceState):

    if state["status"] == "ERROR":
        return "error"

    return "review"


# ==========================================
# 4. VALIDATION HUMAINE
# ==========================================

def human_review(state: MaintenanceState):

    decision = interrupt({
        "type": "HUMAN_APPROVAL",
        "message": (
            "Voulez-vous approuver "
            "la creation de ce ticket ?"
        ),
        "user_id": state["user_id"],
        "draft": state["draft"]
    })

    approved = (
        isinstance(decision, dict)
        and decision.get("approved") is True
    )

    return {
        "approved": approved,
        "status": (
            "APPROVED"
            if approved
            else "REJECTED"
        )
    }


# ==========================================
# 5. ROUTAGE DE LA DECISION
# ==========================================

def route_after_review(state: MaintenanceState):

    if state.get("approved") is True:
        return "execute"

    return "cancel"


# ==========================================
# 6. CREATION SECURISEE DU TICKET
# ==========================================

async def execute_ticket(state: MaintenanceState):

    if state.get("approved") is not True:

        return {
            "status": "ERROR",
            "error": "Validation humaine obligatoire"
        }

    draft = state["draft"]

    try:

        # Le jeton reste dans cette fonction.
        # Il n'est pas ajoute a l'etat LangGraph.

        token = generate_approval_token(
            user_id=state["user_id"],
            equipment_id=draft["equipment_id"],
            title=draft["title"],
            description=draft["description"],
            approved=True
        )

        client = MaintenanceMCPClient()

        result = await client.create_ticket(
            equipment_id=draft["equipment_id"],
            title=draft["title"],
            description=draft["description"],
            approval_token=token
        )

        if result.get("success") is True:

            return {
                "status": "COMPLETED",
                "result": result
            }

        return {
            "status": "ERROR",
            "error": result.get(
                "error",
                "Creation du ticket impossible"
            ),
            "result": result
        }

    except Exception:

        # Pas de nouvelle tentative automatique :
        # le ticket pourrait deja avoir ete enregistre.

        return {
            "status": "ERROR",
            "error": (
                "Execution MCP interrompue. "
                "Verifier les tickets avant de reessayer."
            )
        }


# ==========================================
# 7. ANNULATION
# ==========================================

def cancel_ticket(state: MaintenanceState):

    return {
        "status": "CANCELLED",
        "result": {
            "success": False,
            "message": (
                "Ticket annule par l'utilisateur"
            )
        }
    }


# ==========================================
# 8. CONSTRUCTION DU GRAPHE
# ==========================================

def build_workflow():

    builder = StateGraph(MaintenanceState)

    builder.add_node(
        "prepare_draft",
        prepare_draft
    )

    builder.add_node(
        "human_review",
        human_review
    )

    builder.add_node(
        "execute_ticket",
        execute_ticket
    )

    builder.add_node(
        "cancel_ticket",
        cancel_ticket
    )

    builder.add_edge(
        START,
        "prepare_draft"
    )

    builder.add_conditional_edges(
        "prepare_draft",
        route_after_draft,
        {
            "review": "human_review",
            "error": END
        }
    )

    builder.add_conditional_edges(
        "human_review",
        route_after_review,
        {
            "execute": "execute_ticket",
            "cancel": "cancel_ticket"
        }
    )

    builder.add_edge(
        "execute_ticket",
        END
    )

    builder.add_edge(
        "cancel_ticket",
        END
    )

    checkpointer = InMemorySaver()

    return builder.compile(
        checkpointer=checkpointer
    )


# ==========================================
# 9. SERVICE DE MAINTENANCE
# ==========================================

class MaintenanceWorkflow:

    def __init__(self):

        self.graph = build_workflow()

        self._lock = Lock()

        self._pending = set()

    def get_config(self, thread_id):

        return {
            "configurable": {
                "thread_id": thread_id
            }
        }

    async def start(
        self,
        equipment_id,
        title,
        description
    ):

        thread_id = str(uuid4())

        config = self.get_config(thread_id)

        initial_state = {
            "user_id": LOCAL_USER_ID,
            "equipment_id": equipment_id,
            "title": title,
            "description": description,
            "status": "STARTED"
        }

        result = await self.graph.ainvoke(
            initial_state,
            config=config
        )

        if result.get("__interrupt__"):

            with self._lock:

                self._pending.add(thread_id)

        return thread_id, result

    async def resume(
        self,
        thread_id,
        approved
    ):

        if type(approved) is not bool:

            raise ValueError(
                "Decision invalide"
            )

        config = self.get_config(thread_id)

        # Empêche deux reprises du meme workflow
        # dans cette instance locale.

        with self._lock:

            if thread_id not in self._pending:

                raise ValueError(
                    "Aucune approbation en attente"
                )

            self._pending.remove(thread_id)

        return await self.graph.ainvoke(
            Command(
                resume={
                    "approved": approved
                }
            ),
            config=config
        )


# ==========================================
# 10. DEMONSTRATION INTERACTIVE
# ==========================================

async def main():

    workflow = MaintenanceWorkflow()

    print("\n=== MAINTIDOC - LANGGRAPH ===")

    equipment_id = input(
        "Equipement [EQ001] : "
    ).strip() or "EQ001"

    title = input(
        "Titre du ticket : "
    )

    description = input(
        "Description du probleme : "
    )

    thread_id, result = await workflow.start(
        equipment_id=equipment_id,
        title=title,
        description=description
    )

    print("\nSession :", thread_id)

    if not result.get("__interrupt__"):

        print(
            "Erreur :",
            result.get("error")
        )

        return

    approval_request = (
        result["__interrupt__"][0].value
    )

    draft = approval_request["draft"]

    print("\n--- BROUILLON DU TICKET ---")

    print(
        "Equipement :",
        draft["equipment_id"]
    )

    print(
        "Nom :",
        draft["equipment_name"]
    )

    print(
        "Localisation :",
        draft["location"]
    )

    print(
        "Titre :",
        draft["title"]
    )

    print(
        "Description :",
        draft["description"]
    )

    print("\nStatut : APPROVAL_REQUIRED")

    decision = input(
        "\nApprouver le ticket ? (oui/non) : "
    ).strip().lower()

    result = await workflow.resume(
        thread_id=thread_id,
        approved=(decision == "oui")
    )

    print("\n--- RESULTAT FINAL ---")

    print("Statut :", result["status"])

    if result.get("result"):

        print(result["result"])

    if result.get("error"):

        print(result["error"])


if __name__ == "__main__":

    asyncio.run(main())
