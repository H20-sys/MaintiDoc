from sentence_transformers import SentenceTransformer

from src.config import (
    TEXT_EMBEDDING_MODEL,
    TEXT_EMBEDDING_DIM,
    DEVICE,
    PDF_DIR
)

from src.extraction import extract_pdf


class TextEmbedder:

    def __init__(self):

        print("Chargement du modele d'embeddings...")

        self.model = SentenceTransformer(
            TEXT_EMBEDDING_MODEL,
            device=DEVICE
        )

        dimension = self.model.get_embedding_dimension()
        if dimension != TEXT_EMBEDDING_DIM:
            raise ValueError("Dimension des embeddings incorrecte")

        print("Modele charge avec succes !")

    def embed_text(self, text):

        embedding = self.model.encode(
            text,
            normalize_embeddings=True
        )

        return embedding.tolist()

    def embed_texts(self, texts):

        embeddings = self.model.encode(
            texts,
            batch_size=16,
            show_progress_bar=True,
            normalize_embeddings=True
        )

        return embeddings.tolist()

    def embed_nodes(self, nodes):

        texts = [node.text for node in nodes]

        embeddings = self.embed_texts(texts)

        results = []

        for node, embedding in zip(nodes, embeddings):

            results.append({
                "content": node.text,
                "embedding": embedding,
                "metadata": node.metadata
            })

        return results


if __name__ == "__main__":

    # 1. Extraction du PDF
    nodes, images, tables = extract_pdf(
        PDF_DIR / "attention.pdf"
    )

    # 2. Chargement du modele
    embedder = TextEmbedder()

    # 3. Generation des embeddings
    results = embedder.embed_nodes(nodes)

    print("\n===== RESULTATS =====")

    print("Nombre de vecteurs :", len(results))

    if results:

        print(
            "Dimension du vecteur :",
            len(results[0]["embedding"])
        )

        print("\n10 premieres valeurs :")
        print(results[0]["embedding"][:10])

        print("\nMetadonnees :")
        print(results[0]["metadata"])

    # 4. Test avec une question en francais
    question = "Comment fonctionne le Transformer ?"

    question_embedding = embedder.embed_text(question)

    print("\nQuestion :", question)

    print(
        "Dimension du vecteur de la question :",
        len(question_embedding)
    )
