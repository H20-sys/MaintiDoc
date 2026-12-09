from pathlib import Path

import pymupdf
from llama_index.core import Document
from llama_index.core.node_parser import SentenceSplitter

from src.config import (
    PDF_DIR,
    IMAGE_DIR,
    TABLE_DIR,
    CHUNK_SIZE,
    CHUNK_OVERLAP
)


def extract_pdf(pdf_path):

    pdf_path = Path(pdf_path)

    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF introuvable : {pdf_path}")

    documents = []
    images = []
    tables = []

    image_folder = IMAGE_DIR / pdf_path.stem
    table_folder = TABLE_DIR / pdf_path.stem

    image_folder.mkdir(parents=True, exist_ok=True)
    table_folder.mkdir(parents=True, exist_ok=True)

    with pymupdf.open(pdf_path) as pdf:

        for page_number, page in enumerate(pdf, start=1):

            print(f"Traitement de la page {page_number}")

            # 1. Extraction du texte
            text = page.get_text()

            if text.strip():
                documents.append(
                    Document(
                        text=text,
                        metadata={
                            "source": pdf_path.name,
                            "page": page_number,
                            "type": "text"
                        }
                    )
                )

            # 2. Extraction des images
            for index, image in enumerate(
                page.get_images(full=True), start=1
            ):
                xref = image[0]
                image_data = pdf.extract_image(xref)

                if not image_data:
                    continue

                extension = image_data["ext"]

                image_path = image_folder / (
                    f"page_{page_number}_image_{index}.{extension}"
                )

                image_path.write_bytes(image_data["image"])

                images.append({
                    "source": pdf_path.name,
                    "page": page_number,
                    "path": str(image_path),
                    "type": "image"
                })

            # 3. Extraction des tableaux
            detected_tables = page.find_tables()

            for index, table in enumerate(
                detected_tables.tables, start=1
            ):
                table_text = table.to_markdown()

                table_path = table_folder / (
                    f"page_{page_number}_table_{index}.md"
                )

                table_path.write_text(
                    table_text,
                    encoding="utf-8"
                )

                metadata = {
                    "source": pdf_path.name,
                    "page": page_number,
                    "table_id": index,
                    "type": "table"
                }

                tables.append({
                    "content": table_text,
                    "path": str(table_path),
                    **metadata
                })

                documents.append(
                    Document(
                        text=table_text,
                        metadata=metadata
                    )
                )

    # 4. Decoupage du texte avec LlamaIndex
    splitter = SentenceSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )

    nodes = splitter.get_nodes_from_documents(documents)

    return nodes, images, tables


if __name__ == "__main__":

    pdf_path = PDF_DIR / "attention.pdf"

    nodes, images, tables = extract_pdf(pdf_path)

    print("\n===== RESULTATS =====")
    print("Extraction terminee !")
    print("Nombre de chunks :", len(nodes))
    print("Nombre d'images :", len(images))
    print("Nombre de tableaux :", len(tables))

    if nodes:
        print("\n===== EXEMPLE DE CHUNK =====")
        print(nodes[0].text[:500])

        print("\n===== METADONNEES =====")
        print(nodes[0].metadata)
