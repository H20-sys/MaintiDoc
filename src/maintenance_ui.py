
import asyncio

import streamlit as st

from src.maintenance_db import get_equipments
from src.mcp_client import MaintenanceMCPClient
from src.workflow import MaintenanceWorkflow


# ==========================================
# 1. INITIALISATION DE LA SESSION
# ==========================================

def initialize_session():

    defaults = {
        "maintenance_workflow": None,
        "maintenance_thread_id": None,
        "maintenance_draft": None,
        "maintenance_result": None,
        "maintenance_history": None,
        "maintenance_tickets": None,
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value

    if st.session_state.maintenance_workflow is None:

        st.session_state.maintenance_workflow = (
            MaintenanceWorkflow()
        )


# ==========================================
# 2. EXECUTION ASYNCHRONE
# ==========================================

def run_async(coroutine):

    return asyncio.run(coroutine)


# ==========================================
# 3. HISTORIQUE DES INTERVENTIONS
# ==========================================

def display_history(equipment_id):

    st.subheader("Historique des interventions")

    if st.button(
        "Consulter l'historique",
        key="mcp_history_button",
        type="primary"
    ):

        try:

            with st.spinner("Interrogation du serveur MCP..."):

                client = MaintenanceMCPClient()

                result = run_async(
                    client.get_equipment_history(
                        equipment_id
                    )
                )

            st.session_state.maintenance_history = result

        except Exception:

            st.session_state.maintenance_history = None

            st.error(
                "Impossible de consulter le serveur MCP."
            )

    result = st.session_state.maintenance_history

    if result is None:
        return

    if not result.get("success"):

        st.error(
            result.get("error", "Erreur MCP")
        )

        return

    equipment = result["equipment"]

    if equipment["equipment_id"] != equipment_id:
        return

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Equipement",
        equipment["equipment_id"]
    )

    col2.metric(
        "Interventions",
        result["total_interventions"]
    )

    col3.metric(
        "Statut",
        equipment["status"]
    )

    st.write("Nom :", equipment["name"])

    st.write("Localisation :", equipment["location"])

    history = result.get("history", [])

    if history:

        st.dataframe(
            history,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("Aucune intervention enregistree.")

    with st.expander("Reponse du serveur MCP"):

        st.json(result)


# ==========================================
# 4. CONSULTATION DES TICKETS
# ==========================================

def display_tickets(equipment_id):

    st.subheader("Tickets de maintenance ouverts")

    if st.button(
        "Consulter les tickets",
        key="mcp_tickets_button",
        type="primary"
    ):

        try:

            with st.spinner("Consultation des tickets via MCP..."):

                client = MaintenanceMCPClient()

                result = run_async(
                    client.get_open_tickets(
                        equipment_id
                    )
                )

            st.session_state.maintenance_tickets = result

        except Exception:

            st.session_state.maintenance_tickets = None

            st.error(
                "Impossible de consulter les tickets."
            )

    result = st.session_state.maintenance_tickets

    if result is None:
        return

    if not result.get("success"):

        st.error(
            result.get("error", "Erreur MCP")
        )

        return

    if result.get("equipment_id") != equipment_id:
        return

    st.metric(
        "Nombre de tickets ouverts",
        result.get("total_open_tickets", 0)
    )

    tickets = result.get("tickets", [])

    if tickets:

        st.dataframe(
            tickets,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("Aucun ticket ouvert pour cet equipement.")

    with st.expander("Reponse du serveur MCP"):

        st.json(result)


# ==========================================
# 5. PREPARATION DU BROUILLON
# ==========================================

def prepare_ticket(equipment_id):

    st.subheader("Nouveau ticket de maintenance")

    st.caption(
        "Aucun ticket ne sera cree sans votre approbation."
    )

    if st.session_state.maintenance_draft is not None:

        st.warning(
            "Un brouillon est deja en attente de validation."
        )

        return

    with st.form("maintenance_ticket_form"):

        st.write("Equipement :", equipment_id)

        title = st.text_input(
            "Titre du ticket",
            placeholder="Controle de la pression hydraulique"
        )

        description = st.text_area(
            "Description du probleme",
            placeholder="Decrivez le probleme constate...",
            height=150
        )

        submitted = st.form_submit_button(
            "Preparer le brouillon",
            type="primary"
        )

    if not submitted:
        return

    if not title.strip() or not description.strip():

        st.warning(
            "Le titre et la description sont obligatoires."
        )

        return

    try:

        with st.spinner("Preparation du brouillon par LangGraph..."):

            workflow = (
                st.session_state.maintenance_workflow
            )

            thread_id, result = run_async(
                workflow.start(
                    equipment_id=equipment_id,
                    title=title,
                    description=description
                )
            )

    except Exception:

        st.error(
            "Impossible de preparer le brouillon. "
            "Verifiez PostgreSQL et LangGraph."
        )

        return

    if result.get("__interrupt__"):

        approval_request = (
            result["__interrupt__"][0].value
        )

        st.session_state.maintenance_thread_id = thread_id

        st.session_state.maintenance_draft = (
            approval_request["draft"]
        )

        st.session_state.maintenance_result = None

        st.rerun()

    else:

        st.error(
            result.get(
                "error",
                "Preparation du brouillon impossible."
            )
        )


# ==========================================
# 6. VALIDATION HUMAINE
# ==========================================

def process_decision(approved):

    workflow = st.session_state.maintenance_workflow

    thread_id = st.session_state.maintenance_thread_id

    try:

        with st.spinner("Traitement de votre decision..."):

            result = run_async(
                workflow.resume(
                    thread_id=thread_id,
                    approved=approved
                )
            )

        st.session_state.maintenance_result = result

    except Exception:

        st.session_state.maintenance_result = {
            "status": "ERROR",
            "error": (
                "Execution interrompue. "
                "Consultez les tickets existants "
                "avant toute nouvelle tentative."
            )
        }

    finally:

        st.session_state.maintenance_thread_id = None

        st.session_state.maintenance_draft = None

        st.session_state.maintenance_tickets = None

    st.rerun()


def display_approval():

    draft = st.session_state.maintenance_draft

    if draft is None:
        return

    st.divider()

    st.subheader("Validation humaine obligatoire")

    st.warning("Statut : APPROVAL_REQUIRED")

    with st.container(border=True):

        st.markdown("### Brouillon du ticket")

        col1, col2 = st.columns(2)

        col1.write("**Equipement**")

        col1.text(draft["equipment_id"])

        col2.write("**Localisation**")

        col2.text(draft["location"])

        st.write("**Nom de l'equipement**")

        st.text(draft["equipment_name"])

        st.write("**Titre**")

        st.text(draft["title"])

        st.write("**Description**")

        st.text(draft["description"])

        st.divider()

        st.write(
            "Confirmez-vous la creation de ce ticket ?"
        )

        approve_col, reject_col = st.columns(2)

        approve = approve_col.button(
            "Approuver le ticket",
            key="approve_maintenance_ticket",
            type="primary",
            use_container_width=True
        )

        reject = reject_col.button(
            "Refuser le ticket",
            key="reject_maintenance_ticket",
            use_container_width=True
        )

        if approve and not reject:

            process_decision(True)

        elif reject:

            process_decision(False)


# ==========================================
# 7. AFFICHAGE DU RESULTAT FINAL
# ==========================================

def display_result():

    result = st.session_state.maintenance_result

    if result is None:
        return

    st.divider()

    st.subheader("Resultat de la demande")

    status = result.get("status")

    if status == "COMPLETED":

        st.success(
            "Ticket cree avec succes apres validation humaine."
        )

        ticket = result.get(
            "result", {}
        ).get("ticket", {})

        if ticket:

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Ticket",
                ticket.get("id", "-")
            )

            col2.metric(
                "Equipement",
                ticket.get("equipment_id", "-")
            )

            col3.metric(
                "Statut",
                ticket.get("status", "-")
            )

            st.json(ticket)

    elif status == "CANCELLED":

        st.info(
            "Ticket annule. Aucune creation effectuee."
        )

    else:

        st.error(
            result.get(
                "error",
                "Une erreur est survenue."
            )
        )

    if st.button(
        "Effacer le resultat",
        key="clear_maintenance_result"
    ):

        st.session_state.maintenance_result = None

        st.rerun()


# ==========================================
# 8. PAGE PRINCIPALE DE MAINTENANCE
# ==========================================

def render_maintenance_page():

    initialize_session()

    st.title("Assistant de maintenance")

    st.caption(
        "LangGraph | MCP | PostgreSQL | Human-in-the-loop"
    )

    st.info(
        "Mode demonstration locale - technicien_demo"
    )

    try:

        equipments = get_equipments()

    except Exception:

        st.error(
            "PostgreSQL est inaccessible. "
            "Verifiez le conteneur Docker."
        )

        return

    if not equipments:

        st.warning("Aucun equipement disponible.")

        return

    equipment_map = {
        equipment["equipment_id"]: equipment
        for equipment in equipments
    }

    st.metric(
        "Equipements disponibles",
        len(equipments)
    )

    equipment_id = st.selectbox(
        "Selectionner un equipement",
        options=list(equipment_map.keys()),
        format_func=lambda item: (
            f"{item} - {equipment_map[item]['name']}"
        ),
        key="maintenance_equipment",
        disabled=(
            st.session_state.maintenance_draft is not None
        )
    )

    equipment = equipment_map[equipment_id]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Identifiant",
        equipment_id
    )

    col2.metric(
        "Localisation",
        equipment["location"]
    )

    col3.metric(
        "Etat",
        equipment["status"]
    )

    st.divider()

    history_tab, tickets_tab, create_tab = st.tabs([
        "Historique MCP",
        "Tickets ouverts",
        "Nouveau ticket"
    ])

    with history_tab:

        display_history(equipment_id)

    with tickets_tab:

        display_tickets(equipment_id)

    with create_tab:

        prepare_ticket(equipment_id)

    display_approval()

    display_result()
