
import os
from pathlib import Path
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@contextmanager
def get_connection():
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "maintidoc"),
        user=os.getenv("POSTGRES_USER", "maintidoc"),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5
    )

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Creation des tables de maintenance."""

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE SCHEMA IF NOT EXISTS maintenance;

                CREATE TABLE IF NOT EXISTS maintenance.equipments (
                    equipment_id VARCHAR(20) PRIMARY KEY,
                    name TEXT NOT NULL,
                    location TEXT NOT NULL,
                    status VARCHAR(30) NOT NULL
                );

                CREATE TABLE IF NOT EXISTS maintenance.interventions (
                    id SERIAL PRIMARY KEY,
                    equipment_id VARCHAR(20) NOT NULL
                        REFERENCES maintenance.equipments(equipment_id),
                    intervention_date DATE NOT NULL,
                    description TEXT NOT NULL,
                    technician TEXT NOT NULL,
                    UNIQUE (
                        equipment_id,
                        intervention_date,
                        description
                    )
                );

                CREATE TABLE IF NOT EXISTS maintenance.tickets (
                    id SERIAL PRIMARY KEY,
                    equipment_id VARCHAR(20) NOT NULL
                        REFERENCES maintenance.equipments(equipment_id),
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status VARCHAR(20) DEFAULT 'OPEN',
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    created_by TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS maintenance.approvals (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    equipment_id VARCHAR(20) NOT NULL
                        REFERENCES maintenance.equipments(equipment_id),
                    content_hash TEXT NOT NULL,
                    expires_at TIMESTAMPTZ NOT NULL,
                    used BOOLEAN NOT NULL DEFAULT FALSE
                );
            """)


def seed_data():
    """Insertion de donnees fictives."""

    equipments = [
        ("EQ001", "Pompe hydraulique", "Atelier A", "ACTIVE"),
        ("EQ002", "Compresseur industriel", "Atelier B", "ACTIVE"),
        ("EQ003", "Moteur electrique", "Atelier A", "MAINTENANCE"),
        ("EQ004", "Convoyeur industriel", "Atelier C", "ACTIVE"),
        ("EQ005", "Ventilateur industriel", "Atelier B", "ACTIVE")
    ]

    interventions = [
        (
            "EQ001",
            "2026-11-10",
            "Controle de la pression hydraulique",
            "Technicien A"
        ),
        (
            "EQ001",
            "2026-11-25",
            "Remplacement du filtre hydraulique",
            "Technicien B"
        ),
        (
            "EQ002",
            "2026-11-15",
            "Verification du niveau d'huile",
            "Technicien A"
        ),
        (
            "EQ002",
            "2026-12-01",
            "Detection de vibrations inhabituelles",
            "Technicien C"
        ),
        (
            "EQ003",
            "2026-12-03",
            "Controle suite a une surchauffe",
            "Technicien B"
        ),
        (
            "EQ004",
            "2026-12-05",
            "Inspection de la bande transporteuse",
            "Technicien C"
        ),
        (
            "EQ005",
            "2026-12-06",
            "Nettoyage du ventilateur",
            "Technicien A"
        )
    ]

    with get_connection() as conn:
        with conn.cursor() as cursor:

            cursor.executemany("""
                INSERT INTO maintenance.equipments
                (equipment_id, name, location, status)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, equipments)

            cursor.executemany("""
                INSERT INTO maintenance.interventions
                (
                    equipment_id,
                    intervention_date,
                    description,
                    technician
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, interventions)


def get_equipments():
    """Liste des equipements."""

    with get_connection() as conn:
        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT *
                FROM maintenance.equipments
                ORDER BY equipment_id
            """)

            return [dict(row) for row in cursor.fetchall()]


def get_equipment(equipment_id):
    """Recherche d'un equipement."""

    with get_connection() as conn:
        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT *
                FROM maintenance.equipments
                WHERE equipment_id = %s
            """, (equipment_id,))

            row = cursor.fetchone()

            return dict(row) if row else None


def get_equipment_history(equipment_id):
    """Historique des interventions."""

    with get_connection() as conn:
        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    id,
                    equipment_id,
                    intervention_date::text AS date,
                    description,
                    technician
                FROM maintenance.interventions
                WHERE equipment_id = %s
                ORDER BY intervention_date DESC
            """, (equipment_id,))

            return [dict(row) for row in cursor.fetchall()]


def get_open_tickets(equipment_id):
    """Liste des tickets ouverts."""

    with get_connection() as conn:
        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute("""
                SELECT
                    id,
                    equipment_id,
                    title,
                    description,
                    status,
                    created_at::text AS created_at,
                    created_by
                FROM maintenance.tickets
                WHERE equipment_id = %s
                AND status = 'OPEN'
                ORDER BY created_at DESC
            """, (equipment_id,))

            return [dict(row) for row in cursor.fetchall()]


if __name__ == "__main__":

    init_db()
    seed_data()

    print("Base PostgreSQL de maintenance initialisee !")

    print("\n--- EQUIPEMENTS ---")

    for equipment in get_equipments():
        print(
            equipment["equipment_id"],
            "-",
            equipment["name"],
            "-",
            equipment["status"]
        )

    print("\n--- HISTORIQUE EQ001 ---")

    for intervention in get_equipment_history("EQ001"):
        print(
            intervention["date"],
            "-",
            intervention["description"]
        )

    print("\n--- TICKETS OUVERTS EQ001 ---")

    print(get_open_tickets("EQ001"))
