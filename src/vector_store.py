import hashlib
import json

import psycopg2
import numpy as np

from psycopg2.extras import Json, RealDictCursor
from pgvector.psycopg2 import register_vector

from src.config import (
    POSTGRES_HOST,
    POSTGRES_PORT,
    POSTGRES_DB,
    POSTGRES_USER,
    POSTGRES_PASSWORD,
    TEXT_EMBEDDING_DIM,
    IMAGE_EMBEDDING_DIM,
    TOP_K
)


class VectorStore:

    def __init__(self):

        self.conn = psycopg2.connect(
            host=POSTGRES_HOST,
            port=POSTGRES_PORT,
            dbname=POSTGRES_DB,
            user=POSTGRES_USER,
            password=POSTGRES_PASSWORD
        )

        register_vector(self.conn)

        self.create_tables()

    # Creation des tables
    def create_tables(self):

        with self.conn:
            with self.conn.cursor() as cursor:

                cursor.execute(f"""
                    CREATE TABLE IF NOT EXISTS text_embeddings (
                        id TEXT PRIMARY KEY,
                        content TEXT NOT NULL,
                        embedding VECTOR({TEXT_EMBEDDING_DIM}),
                        metadata JSONB NOT NULL
                    )
                """)

                cursor.execute(f"""
                    CREATE TABLE IF NOT EXISTS image_embeddings (
                        id TEXT PRIMARY KEY,
                        content TEXT NOT NULL,
                        embedding VECTOR({IMAGE_EMBEDDING_DIM}),
                        metadata JSONB NOT NULL
                    )
                """)

        print("Tables vectorielles initialisees !")

    # Generation d'un identifiant stable
    def generate_id(self, record):

        value = json.dumps(
            {
                "content": record["content"],
                "metadata": record["metadata"]
            },
            sort_keys=True,
            ensure_ascii=False
        )

        return hashlib.sha256(
            value.encode("utf-8")
        ).hexdigest()

    # Insertion generique
    def insert_records(self, table, records):

        if table not in (
            "text_embeddings",
            "image_embeddings"
        ):
            raise ValueError("Table non autorisee")

        with self.conn:
            with self.conn.cursor() as cursor:

                for record in records:

                    record_id = self.generate_id(record)

                    cursor.execute(f"""
                        INSERT INTO {table}
                        (id, content, embedding, metadata)
                        VALUES (%s, %s, %s, %s)

                        ON CONFLICT (id)
                        DO UPDATE SET
                            content = EXCLUDED.content,
                            embedding = EXCLUDED.embedding,
                            metadata = EXCLUDED.metadata
                    """, (
                        record_id,
                        record["content"],
                        np.array(
                            record["embedding"],
                            dtype=np.float32
                        ),
                        Json(record["metadata"])
                    ))

        print(
            f"{len(records)} vecteurs traites dans {table}"
        )

    # Insertion des vecteurs textuels
    def insert_texts(self, records):

        self.insert_records(
            "text_embeddings",
            records
        )

    # Insertion des vecteurs visuels
    def insert_images(self, records):

        self.insert_records(
            "image_embeddings",
            records
        )

    # Recherche par similarite cosinus
    def search(self, table, embedding, top_k=TOP_K):

        if table not in (
            "text_embeddings",
            "image_embeddings"
        ):
            raise ValueError("Table non autorisee")

        vector = np.array(
            embedding,
            dtype=np.float32
        )

        with self.conn:
            with self.conn.cursor(
                cursor_factory=RealDictCursor
            ) as cursor:

                cursor.execute(f"""
                    SELECT
                        id,
                        content,
                        metadata,
                        1 - (embedding <=> %s)
                            AS similarity

                    FROM {table}

                    ORDER BY embedding <=> %s

                    LIMIT %s
                """, (
                    vector,
                    vector,
                    top_k
                ))

                return [
                    dict(row)
                    for row in cursor.fetchall()
                ]

    # Recherche textuelle
    def search_text(self, embedding, top_k=TOP_K):

        return self.search(
            "text_embeddings",
            embedding,
            top_k
        )

    # Recherche visuelle
    def search_images(self, embedding, top_k=TOP_K):

        return self.search(
            "image_embeddings",
            embedding,
            top_k
        )

    # NOUVEAU : recherche par type de document
    def search_by_type(
        self,
        embedding,
        doc_type,
        top_k=TOP_K
    ):

        if doc_type not in (
            "text",
            "table",
            "image_caption"
        ):
            raise ValueError(
                f"Type de document non autorise : {doc_type}"
            )

        vector = np.array(
            embedding,
            dtype=np.float32
        )

        with self.conn:
            with self.conn.cursor(
                cursor_factory=RealDictCursor
            ) as cursor:

                cursor.execute("""
                    SELECT
                        id,
                        content,
                        metadata,
                        1 - (embedding <=> %s)
                            AS similarity

                    FROM text_embeddings

                    WHERE metadata->>'type' = %s

                    ORDER BY embedding <=> %s

                    LIMIT %s
                """, (
                    vector,
                    doc_type,
                    vector,
                    top_k
                ))

                return [
                    dict(row)
                    for row in cursor.fetchall()
                ]

    # Nombre de vecteurs stockes
    def count_records(self):

        counts = {}

        with self.conn:
            with self.conn.cursor() as cursor:

                for table in (
                    "text_embeddings",
                    "image_embeddings"
                ):

                    cursor.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    )

                    counts[table] = cursor.fetchone()[0]

        return counts

    # Fermeture de la connexion
    def close(self):

        self.conn.close()


if __name__ == "__main__":

    store = VectorStore()

    try:

        print("\n===== BASE VECTORIELLE =====")

        print(store.count_records())

    finally:

        store.close()

        print("Connexion fermee.")
