import torch

from PIL import Image

from transformers import (
    CLIPModel,
    CLIPProcessor,
    BlipProcessor,
    BlipForConditionalGeneration
)

from src.config import (
    CLIP_MODEL,
    BLIP_MODEL,
    DEVICE,
    IMAGE_EMBEDDING_DIM,
    PDF_DIR
)

from src.extraction import extract_pdf


class ImageProcessor:

    def __init__(self):

        print("Chargement de CLIP...")

        self.clip_processor = CLIPProcessor.from_pretrained(
            CLIP_MODEL
        )

        self.clip_model = CLIPModel.from_pretrained(
            CLIP_MODEL
        ).to(DEVICE)

        self.clip_model.eval()

        print("Chargement de BLIP...")

        self.blip_processor = BlipProcessor.from_pretrained(
            BLIP_MODEL
        )

        self.blip_model = (
            BlipForConditionalGeneration.from_pretrained(
                BLIP_MODEL
            ).to(DEVICE)
        )

        self.blip_model.eval()

        print("Modeles CLIP et BLIP charges !")

    # Vectorisation de l'image avec CLIP
    def embed_image(self, image_path):

        with Image.open(image_path) as img:
            image = img.convert("RGB")

        inputs = self.clip_processor(
            images=image,
            return_tensors="pt"
        ).to(DEVICE)

        with torch.inference_mode():

            features = self.clip_model.get_image_features(
                **inputs
            )

            features = torch.nn.functional.normalize(
                features,
                p=2,
                dim=-1
            )

        embedding = features[0].cpu().tolist()

        if len(embedding) != IMAGE_EMBEDDING_DIM:
            raise ValueError("Dimension CLIP incorrecte")

        return embedding

    # Description de l'image avec BLIP
    def describe_image(self, image_path):

        with Image.open(image_path) as img:
            image = img.convert("RGB")

        inputs = self.blip_processor(
            images=image,
            return_tensors="pt"
        ).to(DEVICE)

        with torch.inference_mode():

            output = self.blip_model.generate(
                **inputs,
                max_new_tokens=50
            )

        description = self.blip_processor.decode(
            output[0],
            skip_special_tokens=True
        )

        return description

    # Vectorisation d'une requete textuelle avec CLIP
    def embed_query(self, query):

        inputs = self.clip_processor(
            text=[query],
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=77
        ).to(DEVICE)

        with torch.inference_mode():

            features = self.clip_model.get_text_features(
                **inputs
            )

            features = torch.nn.functional.normalize(
                features,
                p=2,
                dim=-1
            )

        return features[0].cpu().tolist()

    # Traitement de toutes les images
    def process_images(self, images):

        results = []

        for index, image in enumerate(images, start=1):

            print(
                f"Traitement image {index}/{len(images)}"
            )

            embedding = self.embed_image(image["path"])

            description = self.describe_image(
                image["path"]
            )

            results.append({
                "content": description,
                "embedding": embedding,
                "metadata": {
                    **image,
                    "description": description
                }
            })

        return results


if __name__ == "__main__":

    nodes, images, tables = extract_pdf(
        PDF_DIR / "attention.pdf"
    )

    processor = ImageProcessor()

    results = processor.process_images(images)

    print("\n===== RESULTATS =====")

    print("Nombre d'images traitees :", len(results))

    for result in results:

        print("\n-------------------------")

        print("Image :", result["metadata"]["path"])

        print("Page :", result["metadata"]["page"])

        print("Description :", result["content"])

        print(
            "Dimension du vecteur :",
            len(result["embedding"])
        )

    query = "Transformer architecture diagram"

    query_embedding = processor.embed_query(query)

    print("\nDimension requete CLIP :", len(query_embedding))
