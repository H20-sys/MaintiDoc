from pathlib import Path

from src.config import PDF_DIR
from src.extraction import extract_pdf
from src.embeddings import TextEmbedder
from src.image_processing import ImageProcessor
from src.vector_store import VectorStore


class IngestionPipeline:

    def __init__(self):

        self.text_embedder = TextEmbedder()
        self.image_processor = ImageProcessor()

    def ingest_pdf(self, pdf_path):

        pdf_path = Path(pdf_path)

        print(f"\nIndexation de : {pdf_path.name}")

        # 1. Extraction multimodale
        print("\n[1/4] Extraction du PDF")

        nodes, images, tables = extract_pdf(pdf_path)

        # 2. Embeddings textuels
        print("\n[2/4] Vectorisation des textes")

        text_records = self.text_embedder.embed_nodes(
            nodes
        )

        # 3. Traitement des images
        print("\n[3/4] Traitement des images")

        image_records = self.image_processor.process_images(
            images
        )

        # Vectorisation des descriptions BLIP
        for image_record in image_records:

            description = image_record["content"]

            text_records.append({
                "content": description,
                "embedding": self.text_embedder.embed_text(
                    description
                ),
                "metadata": {
                    **image_record["metadata"],
                    "type": "image_caption",
                    "generated_by": "BLIP"
                }
            })

        # 4. Stockage dans PGVector
        print("\n[4/4] Stockage dans PGVector")

        store = VectorStore()

        try:

            store.insert_texts(text_records)
            store.insert_images(image_records)

            counts = store.count_records()

        finally:

            store.close()

        result = {
            "document": pdf_path.name,
            "chunks": len(nodes),
            "images": len(images),
            "tables": len(tables),
            "text_vectors": len(text_records),
            "image_vectors": len(image_records),
            "database_counts": counts
        }

        return result

    def ingest_directory(self, directory=PDF_DIR):

        pdf_files = sorted(
            Path(directory).glob("*.pdf")
        )

        results = []

        for pdf_path in pdf_files:

            result = self.ingest_pdf(pdf_path)

            results.append(result)

        return results


if __name__ == "__main__":

    pipeline = IngestionPipeline()

    result = pipeline.ingest_pdf(
        PDF_DIR / "attention.pdf"
    )

    print("\n===== INDEXATION TERMINEE =====")

    for key, value in result.items():

        print(f"{key} : {value}")
