
import hashlib
import json
import secrets
import hmac

from psycopg2.extras import RealDictCursor

from src.maintenance_db import get_connection


APPROVAL_TTL_SECONDS = 300


def hash_token(token: str) -> str:
    """Calcule l'empreinte SHA-256 du jeton."""

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def normalize_content(equipment_id, title, description):

    return {
        "equipment_id": equipment_id.strip().upper(),
        "title": title.strip(),
        "description": description.strip()
    }


def hash_content(equipment_id, title, description):
    """Empreinte du contenu exact a approuver."""

    content = normalize_content(
        equipment_id,
        title,
        description
    )

    payload = json.dumps(
        content,
        sort_keys=True,
        ensure_ascii=False
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def generate_approval_token(
    user_id,
    equipment_id,
    title,
    description,
    *,
    approved=False
):
    """
    Fonction reservee au backend de validation humaine.
    Ne doit jamais etre exposee comme outil MCP ou LLM.
    """

    if approved is not True:
        raise PermissionError(
            "Validation humaine obligatoire"
        )

    if not user_id.strip():
        raise ValueError("Utilisateur invalide")

    content = normalize_content(
        equipment_id,
        title,
        description
    )

    equipment_id = content["equipment_id"]
    title = content["title"]
    description = content["description"]

    if not equipment_id or not title or not description:
        raise ValueError("Contenu du ticket incomplet")

    token = secrets.token_urlsafe(32)

    token_hash = hash_token(token)

    content_hash = hash_content(
        equipment_id,
        title,
        description
    )

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT equipment_id
                FROM maintenance.equipments
                WHERE equipment_id = %s
            """, (equipment_id,))

            if cursor.fetchone() is None:
                raise ValueError(
                    "Equipement introuvable"
                )

            cursor.execute("""
                INSERT INTO maintenance.approvals (
                    token_hash,
                    user_id,
                    equipment_id,
                    content_hash,
                    expires_at,
                    used
                )
                VALUES (
                    %s, %s, %s, %s,
                    NOW() + (%s * INTERVAL '1 second'),
                    FALSE
                )
            """, (
                token_hash,
                user_id,
                equipment_id,
                content_hash,
                APPROVAL_TTL_SECONDS
            ))

    return token


def create_approved_ticket(
    user_id,
    equipment_id,
    title,
    description,
    approval_token
):
    """Verification et creation transactionnelle."""

    content = normalize_content(
        equipment_id,
        title,
        description
    )

    equipment_id = content["equipment_id"]
    title = content["title"]
    description = content["description"]

    if not equipment_id or not title or not description:
        return {
            "success": False,
            "error": "Contenu du ticket incomplet"
        }

    if not approval_token.strip():
        return {
            "success": False,
            "error": "Validation humaine obligatoire"
        }

    token_hash = hash_token(approval_token)

    content_hash = hash_content(
        equipment_id,
        title,
        description
    )

    # Une approbation correspond a une operation unique.
    idempotency_key = token_hash

    with get_connection() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            # Verrouillage contre les appels concurrents.
            cursor.execute("""
                SELECT *
                FROM maintenance.approvals
                WHERE token_hash = %s
                FOR UPDATE
            """, (token_hash,))

            approval = cursor.fetchone()

            if approval is None:
                return {
                    "success": False,
                    "error": "Jeton invalide"
                }

            if approval["user_id"] != user_id:
                return {
                    "success": False,
                    "error": "Utilisateur non autorise"
                }

            if approval["equipment_id"] != equipment_id:
                return {
                    "success": False,
                    "error": "Equipement non autorise"
                }

            if not hmac.compare_digest(
                approval["content_hash"],
                content_hash
            ):
                return {
                    "success": False,
                    "error": "Contenu modifie apres approbation"
                }

            if approval["used"]:
                return {
                    "success": False,
                    "error": "Jeton deja utilise"
                }

            cursor.execute("""
                SELECT expires_at <= clock_timestamp()
                    AS expired
                FROM maintenance.approvals
                WHERE token_hash = %s
            """, (token_hash,))

            if cursor.fetchone()["expired"]:
                return {
                    "success": False,
                    "error": "Jeton expire"
                }

            cursor.execute("""
                INSERT INTO maintenance.tickets (
                    equipment_id,
                    title,
                    description,
                    status,
                    created_by,
                    idempotency_key
                )
                VALUES (
                    %s, %s, %s, 'OPEN', %s, %s
                )
                ON CONFLICT (idempotency_key)
                DO NOTHING
                RETURNING
                    id,
                    equipment_id,
                    title,
                    description,
                    status,
                    created_by,
                    created_at::text AS created_at
            """, (
                equipment_id,
                title,
                description,
                user_id,
                idempotency_key
            ))

            ticket = cursor.fetchone()

            if ticket is None:
                return {
                    "success": False,
                    "error": "Operation deja executee"
                }

            cursor.execute("""
                UPDATE maintenance.approvals
                SET used = TRUE
                WHERE token_hash = %s
            """, (token_hash,))

            return {
                "success": True,
                "message": "Ticket cree avec succes",
                "ticket": dict(ticket)
            }
