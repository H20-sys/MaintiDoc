
from mcp.server.fastmcp import FastMCP

from src import maintenance_db as db
from src.security import create_approved_ticket


mcp = FastMCP("MaintiDoc-Maintenance")

# Identite fictive pour le prototype local.
LOCAL_USER_ID = "technicien_demo"


@mcp.tool()
def get_equipment_history(equipment_id: str) -> dict:
    """
    Consulte l'historique des interventions
    d'un equipement industriel.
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
    Consulte les tickets de maintenance ouverts.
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
    Cree un ticket uniquement apres validation humaine.
    Le jeton doit etre fourni par le backend de confiance.
    """

    equipment_id = equipment_id.strip().upper()

    if db.get_equipment(equipment_id) is None:
        return {
            "success": False,
            "error": "Equipement introuvable"
        }

    return create_approved_ticket(
        user_id=LOCAL_USER_ID,
        equipment_id=equipment_id,
        title=title,
        description=description,
        approval_token=approval_token
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
