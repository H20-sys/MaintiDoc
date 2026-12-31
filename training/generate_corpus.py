from pathlib import Path
import json
import pymupdf as fitz

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "data" / "pdfs" / "maintenance"
TRAINING_DIR = BASE_DIR / "training" / "data"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TRAINING_DIR.mkdir(parents=True, exist_ok=True)

FAMILIES = {
    "pompe": {
        "equipment_id": "EQ001",
        "name": "Pompe hydraulique",
        "topics": [
            ("Pression hydraulique", "pression instable",
             "capteur de pression et circuit hydraulique"),
            ("Cavitation", "bruit inhabituel",
             "conditions d'aspiration du fluide"),
            ("Filtration", "contamination du fluide",
             "etat du filtre hydraulique"),
            ("Fuites", "presence de fluide au sol",
             "raccords et joints"),
            ("Temperature", "echauffement inhabituel",
             "temperature du fluide"),
            ("Debit", "diminution du debit",
             "circuit de circulation"),
            ("Vibrations", "vibrations excessives",
             "fixations et alignement"),
            ("Lubrification", "usure mecanique",
             "qualite du lubrifiant"),
            ("Reservoir", "niveau de fluide anormal",
             "reservoir hydraulique"),
            ("Soupape", "variation de pression",
             "soupape de regulation"),
            ("Joints", "perte d'etancheite",
             "joints hydrauliques"),
            ("Moteur", "fonctionnement irregulier",
             "moteur d'entrainement"),
            ("Flexibles", "degradation visible",
             "flexibles hydrauliques"),
            ("Capteurs", "mesure incoherente",
             "capteurs du circuit"),
            ("Alignement", "bruit mecanique",
             "alignement des composants"),
            ("Contamination", "particules dans le fluide",
             "proprete du circuit"),
            ("Maintenance preventive", "inspection planifiee",
             "historique des interventions"),
            ("Maintenance corrective", "defaut signale",
             "rapport de diagnostic"),
            ("Securite", "condition de travail dangereuse",
             "procedures de consignation"),
            ("Historique", "panne recurrente",
             "tickets et interventions precedentes"),
        ],
    },
    "compresseur": {
        "equipment_id": "EQ002",
        "name": "Compresseur industriel",
        "topics": [
            ("Pression", "pression de sortie instable",
             "capteur de pression"),
            ("Vibrations", "vibrations inhabituelles",
             "fixations et roulements"),
            ("Lubrification", "niveau d'huile anormal",
             "circuit de lubrification"),
            ("Refroidissement", "temperature excessive",
             "systeme de refroidissement"),
            ("Filtre a air", "restriction du debit d'air",
             "filtre d'admission"),
            ("Fuites d'air", "perte de pression",
             "raccords pneumatiques"),
            ("Condensation", "presence d'humidite",
             "systeme de separation des condensats"),
            ("Moteur", "fonctionnement irregulier",
             "moteur electrique"),
            ("Courroie", "bruit de transmission",
             "courroie et transmission"),
            ("Roulements", "bruit mecanique",
             "roulements"),
            ("Ventilation", "echauffement du carter",
             "systeme de ventilation"),
            ("Capteurs", "mesure incoherente",
             "instrumentation"),
            ("Soupape", "regulation anormale",
             "systeme de regulation"),
            ("Consommation", "consommation energetique elevee",
             "historique energetique"),
            ("Debit", "production d'air insuffisante",
             "circuit pneumatique"),
            ("Separateur", "presence d'huile dans l'air",
             "systeme de separation"),
            ("Maintenance preventive", "inspection planifiee",
             "plan de maintenance"),
            ("Maintenance corrective", "defaut signale",
             "rapport de diagnostic"),
            ("Securite", "risque lie a la pression",
             "procedures de consignation"),
            ("Historique", "incident recurrent",
             "tickets et interventions precedentes"),
        ],
    },
}


def build_document(family, equipment, topic, symptom, component):
    return [
        (
            "Contexte technique",
            f"Cette fiche pedagogique concerne le "
            f"{equipment['name'].lower()} "
            f"identifie par {equipment['equipment_id']}. "
            f"Le sujet traite de : {topic.lower()}."
        ),
        (
            "Symptomes observes",
            f"Le scenario simule concerne le symptome suivant : "
            f"{symptom}. Cette observation ne constitue pas "
            f"une confirmation de panne."
        ),
        (
            "Diagnostic preliminaire",
            f"Le technicien doit examiner les informations "
            f"disponibles concernant : {component}. "
            f"Les mesures doivent etre comparees aux "
            f"specifications officielles du constructeur."
        ),
        (
            "Maintenance",
            f"Consulter les interventions precedentes relatives "
            f"a {topic.lower()}. Documenter les observations "
            f"et demander une evaluation par un technicien "
            f"habilite avant toute intervention."
        ),
        (
            "Securite et tracabilite",
            "Respecter les procedures de securite et de "
            "consignation applicables. Aucune intervention "
            "physique ne doit etre declenchee automatiquement. "
            "La creation d'un ticket exige une validation humaine."
        ),
    ]


def create_pdf(path, title, sections, document_id):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    page.insert_text(
        (45, 45),
        "MAINTIDOC - CORPUS PEDAGOGIQUE",
        fontsize=16,
        color=(0.08, 0.20, 0.35),
    )

    page.insert_text(
        (45, 70),
        "DOCUMENT SYNTHETIQUE - NON CONSTRUCTEUR",
        fontsize=10,
        color=(0.75, 0.15, 0.15),
    )

    page.insert_text(
        (45, 100),
        title,
        fontsize=14,
    )

    y = 135

    for heading, text in sections:
        page.insert_text(
            (45, y),
            heading,
            fontsize=12,
            color=(0.08, 0.20, 0.35),
        )

        remaining = page.insert_textbox(
            fitz.Rect(45, y + 12, 550, y + 95),
            text,
            fontsize=10,
            lineheight=1.4,
        )

        if remaining < 0:
            raise RuntimeError(
                f"Texte trop long dans {document_id}"
            )

        y += 110

    page.insert_text(
        (45, 790),
        f"Reference : {document_id} | Version 1.0 | Page 1",
        fontsize=9,
    )

    doc.set_metadata({
        "title": title,
        "author": "MaintiDoc - Corpus synthetique",
        "subject": "Simulation pedagogique de maintenance",
        "keywords": "maintenance, synthetic, educational",
    })

    doc.save(str(path))
    doc.close()


def main():
    manifest = []

    for family, equipment in FAMILIES.items():
        for index, item in enumerate(
            equipment["topics"], start=1
        ):
            topic, symptom, component = item

            document_id = f"{family.upper()}-{index:03d}"
            filename = f"{document_id.lower()}.pdf"
            path = OUTPUT_DIR / filename

            title = f"{equipment['name']} - {topic}"

            sections = build_document(
                family,
                equipment,
                topic,
                symptom,
                component,
            )

            create_pdf(
                path,
                title,
                sections,
                document_id,
            )

            manifest.append({
                "document_id": document_id,
                "filename": filename,
                "family": family,
                "equipment_id": equipment["equipment_id"],
                "title": title,
                "topic": topic,
                "symptom": symptom,
                "component": component,
                "source_type": "synthetic",
                "version": "1.0",
                "language": "fr",
                "access_level": "technician",
                "human_verified": False,
                "passages": [
                    {
                        "passage_id": f"{document_id}-{i}",
                        "page": 1,
                        "section": heading,
                        "text": text,
                    }
                    for i, (heading, text)
                    in enumerate(sections, start=1)
                ],
            })

            print(f"[OK] {filename}")

    manifest_path = TRAINING_DIR / "corpus_manifest.json"

    manifest_path.write_text(
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n=== CORPUS GENERE ===")
    print(f"Documents : {len(manifest)}")
    print(f"Passages : {sum(len(d['passages']) for d in manifest)}")
    print(f"PDF : {OUTPUT_DIR}")
    print(f"Manifest : {manifest_path}")


if __name__ == "__main__":
    main()