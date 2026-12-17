
from mcp.server.fastmcp import FastMCP

from src import maintenance_db as db


# Initialisation du serveur MCP
mcp = FastMCP("MaintiDoc-Maintenance")


@mcp.tool()
def get_equipment_history(equipment_id: str) -> dict:
    """
    Consulte l'historique des interventions
    d'un equipement industriel.

    Args:
        equipment_id: Identifiant de l'equipement,
                      par exemple EQ001.
    """

    equipment_id = equipment_id.strip().upper()

    equipment = db.get_equipment(equipment_id)

    if equipment is None:
        return {
            "success": False,
            "error": "Equipement introuvable",
            "equipment_id": equipment_id
        }

    history = db.get_equipment_history(equipment_id)

    return {
        "success": True,
        "equipment": equipment,
        "total_interventions": len(history),
        "history": history
    }


@mcp.tool()
def get_open_tickets(equipment_id: str) -> dict:
    """
    Consulte les tickets de maintenance ouverts
    pour un equipement industriel.

    Args:
        equipment_id: Identifiant de l'equipement.
    """

    equipment_id = equipment_id.strip().upper()

    equipment = db.get_equipment(equipment_id)

    if equipment is None:
        return {
            "success": False,
            "error": "Equipement introuvable",
            "equipment_id": equipment_id
        }

    tickets = db.get_open_tickets(equipment_id)

    return {
        "success": True,
        "equipment_id": equipment_id,
        "total_open_tickets": len(tickets),
        "tickets": tickets
    }


@mcp.tool()
def create_ticket(
    equipment_id: str,
    title: str,
    description: str,
    approval_token: str
) -> dict:
    """
    Cree un ticket de maintenance uniquement
    apres validation humaine autorisee.

    Args:
        equipment_id: Identifiant de l'equipement.
        title: Titre du ticket.
        description: Description du probleme.
        approval_token: Jeton de validation humaine.
    """

    equipment_id = equipment_id.strip().upper()

    if db.get_equipment(equipment_id) is None:
        return {
            "success": False,
            "error": "Equipement introuvable"
        }

    if not title.strip() or not description.strip():
        return {
            "success": False,
            "error": "Titre ou description vide"
        }

    if not approval_token.strip():
        return {
            "success": False,
            "error": "Validation humaine obligatoire"
        }

    # La creation reste bloquee jusqu'a
    # l'implementation du controle des autorisations.
    return {
        "success": False,
        "error": "Service de validation non active",
        "status": "APPROVAL_REQUIRED"
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
