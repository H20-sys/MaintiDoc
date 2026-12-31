import json
import random
import csv
from pathlib import Path
from collections import Counter, defaultdict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "training" / "data"
MANIFEST = DATA_DIR / "corpus_manifest.json"

SEED = 42
rng = random.Random(SEED)


def load_corpus():
    if not MANIFEST.exists():
        raise FileNotFoundError(
            "Corpus absent. Executer generate_corpus.py."
        )

    with MANIFEST.open(encoding="utf-8") as file:
        documents = json.load(file)

    assert len(documents) == 40
    return documents


def split_documents(documents):
    families = defaultdict(list)

    for document in documents:
        families[document["family"]].append(document)

    splits = {
        "train": [],
        "validation": [],
        "test": [],
    }

    for family, items in sorted(families.items()):
        items = sorted(
            items,
            key=lambda x: x["document_id"]
        )

        rng.shuffle(items)

        assert len(items) == 20

        splits["train"].extend(items[:16])
        splits["validation"].extend(items[16:18])
        splits["test"].extend(items[18:20])

    return splits


def generate_questions(document):
    equipment = document["equipment_id"]
    topic = document["topic"].lower()
    symptom = document["symptom"]
    component = document["component"]

    return [
        (
            f"Quel document traite de {topic} "
            f"pour l'equipement {equipment} ?",
            0,
        ),
        (
            f"Quelle fiche technique de {equipment} "
            f"concerne {topic} ?",
            0,
        ),
        (
            f"Quel symptome est associe au sujet "
            f"{topic} pour {equipment} ?",
            1,
        ),
        (
            f"Dans quel scenario de {equipment} "
            f"observe-t-on {symptom} ?",
            1,
        ),
        (
            f"Quel composant faut-il examiner "
            f"pour {topic} sur {equipment} ?",
            2,
        ),
        (
            f"Quelle information de diagnostic "
            f"concerne {component} pour "
            f"{equipment}, sujet {topic} ?",
            2,
        ),
    ]


def build_example(
    query_id,
    query,
    document,
    passage,
    label,
    split,
    negative_type,
):
    return {
        "query_id": query_id,
        "query": query,
        "passage": (
            document["title"]
            + " | "
            + passage["section"]
            + " | "
            + passage["text"]
        ),
        "label": float(label),
        "document_id": document["document_id"],
        "passage_id": passage["passage_id"],
        "equipment_id": document["equipment_id"],
        "family": document["family"],
        "page": passage["page"],
        "split": split,
        "negative_type": negative_type,
        "source_type": "synthetic",
        "human_verified": False,
    }


def generate_examples(documents, split):
    examples = []

    for document in documents:
        for index, (query, section_index) in enumerate(
            generate_questions(document), start=1
        ):
            query_id = (
                f"{document['document_id']}-Q{index:02d}"
            )

            positive = document["passages"][section_index]

            examples.append(
                build_example(
                    query_id,
                    query,
                    document,
                    positive,
                    1,
                    split,
                    "positive",
                )
            )

            same_family = [
                other for other in documents
                if other["family"] == document["family"]
                and other["document_id"]
                != document["document_id"]
            ]

            other_family = [
                other for other in documents
                if other["family"] != document["family"]
            ]

            # Passage different du meme document.
            alternative_sections = [
                i for i in range(3)
                if i != section_index
            ]

            negative_section = rng.choice(
                alternative_sections
            )

            examples.append(
                build_example(
                    query_id,
                    query,
                    document,
                    document["passages"][negative_section],
                    0,
                    split,
                    "same_document",
                )
            )

            # Document de la meme famille.
            hard_negative = rng.choice(same_family)

            examples.append(
                build_example(
                    query_id,
                    query,
                    hard_negative,
                    hard_negative["passages"][section_index],
                    0,
                    split,
                    "same_family",
                )
            )

            # Deux documents de l'autre famille.
            for negative in rng.sample(other_family, 2):
                examples.append(
                    build_example(
                        query_id,
                        query,
                        negative,
                        negative["passages"][section_index],
                        0,
                        split,
                        "other_family",
                    )
                )

    rng.shuffle(examples)
    return examples


def save_jsonl(path, examples):
    with path.open("w", encoding="utf-8") as file:
        for example in examples:
            file.write(
                json.dumps(
                    example,
                    ensure_ascii=False
                ) + "\n"
            )


def validate_dataset(datasets):
    document_sets = {
        split: {
            row["document_id"]
            for row in examples
        }
        for split, examples in datasets.items()
    }

    assert not (
        document_sets["train"]
        & document_sets["validation"]
    )

    assert not (
        document_sets["train"]
        & document_sets["test"]
    )

    assert not (
        document_sets["validation"]
        & document_sets["test"]
    )

    all_pairs = set()

    for split, examples in datasets.items():
        groups = defaultdict(list)

        for example in examples:
            groups[example["query_id"]].append(example)

            pair = (
                example["query"],
                example["passage"],
            )

            assert pair not in all_pairs, (
                "Paire question/passage dupliquee"
            )

            all_pairs.add(pair)

        for query_id, rows in groups.items():
            assert len(rows) == 5, query_id
            assert sum(
                row["label"] for row in rows
            ) == 1, query_id

    assert sum(
        len(rows) for rows in datasets.values()
    ) == 1200

    print("[OK] Aucun document partage entre les splits")
    print("[OK] Aucune paire exacte dupliquee")
    print("[OK] Structure des groupes valide")


def main():
    documents = load_corpus()
    splits = split_documents(documents)

    datasets = {
        split: generate_examples(items, split)
        for split, items in splits.items()
    }

    validate_dataset(datasets)

    summary = {
        "seed": SEED,
        "source": "synthetic",
        "human_verified": False,
        "splits": {},
    }

    all_examples = []

    for split, examples in datasets.items():
        output = DATA_DIR / f"{split}.jsonl"

        save_jsonl(output, examples)
        all_examples.extend(examples)

        labels = Counter(
            row["label"] for row in examples
        )

        query_count = len({
            row["query_id"] for row in examples
        })

        summary["splits"][split] = {
            "documents": len(splits[split]),
            "queries": query_count,
            "examples": len(examples),
            "positive": labels[1.0],
            "negative": labels[0.0],
            "document_ids": [
                d["document_id"]
                for d in splits[split]
            ],
        }

        print(f"\n=== {split.upper()} ===")
        print("Documents :", len(splits[split]))
        print("Questions :", query_count)
        print("Exemples :", len(examples))
        print("Positifs :", labels[1.0])
        print("Negatifs :", labels[0.0])

    review_path = DATA_DIR / "dataset_review.csv"

    with review_path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(all_examples[0].keys())
            + ["review_notes"],
            delimiter=";",
        )

        writer.writeheader()

        for row in all_examples:
            writer.writerow({
                **row,
                "review_notes": "",
            })

    summary["total_examples"] = len(all_examples)

    (DATA_DIR / "dataset_summary.json").write_text(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8",
    )

    print("\n=== DATASET GENERE ===")
    print("Total :", len(all_examples))
    print("Dossier :", DATA_DIR)
    print("Validation humaine : EN ATTENTE")


if __name__ == "__main__":
    main()