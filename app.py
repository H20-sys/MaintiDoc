from pathlib import Path

import streamlit as st

from src.agent import DocumentAgent
from src.config import PDF_DIR, IMAGE_DIR, OLLAMA_MODEL
from src.vector_store import VectorStore
from src.ingestion import IngestionPipeline
from src.rag import MultimodalRAG
from src.maintenance_ui import render_maintenance_page


# ==================================================
# CONFIGURATION DE LA PAGE
# ==================================================

st.set_page_config(
    page_title="MaintiDoc AI",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==================================================
# PERSONNALISATION VISUELLE
# ==================================================

st.markdown("""
<style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    [data-testid="stMetric"] {
        border: 1px solid #94a3b855;
        border-radius: 12px;
        padding: 18px;
    }

    [data-testid="stSidebar"] {
        background-color: #14283f;
    }

    [data-testid="stSidebar"] * {
        color: white;
    }

    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)


# ==================================================
# CHARGEMENT DES MODELES
# ==================================================

@st.cache_resource
def load_rag():
    return MultimodalRAG()


@st.cache_resource
def load_agent():
    return DocumentAgent(rag=load_rag())


@st.cache_resource
def load_pipeline():
    return IngestionPipeline()


# ==================================================
# STATISTIQUES POSTGRESQL
# ==================================================

def get_statistics():

    store = VectorStore()

    try:
        return store.count_records()

    finally:
        store.close()


# ==================================================
# INITIALISATION DE LA SESSION
# ==================================================

if "messages" not in st.session_state:
    st.session_state.messages = []


# ==================================================
# BARRE LATERALE
# ==================================================

with st.sidebar:

    st.title("⚙️ MaintiDoc")

    st.caption("Intelligent Maintenance Assistant")

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Tableau de bord",
            "Documents PDF",
            "Assistant RAG",
            "Assistant agentique"
        ]
    )

    st.divider()

    st.markdown("### Technologies")

    st.markdown("""
    - LlamaIndex
    - PostgreSQL / PGVector
    - MiniLM
    - CLIP et BLIP
    - Qwen / Ollama
    - LangChain
    - LangGraph
    - Model Context Protocol (MCP)
    - Human-in-the-loop
    """)

    st.divider()

    st.caption("Exécution locale — CPU")

    st.caption("Mode démonstration")


# ==================================================
# PAGE 1 : TABLEAU DE BORD
# ==================================================

if page == "Tableau de bord":

    st.title("Tableau de bord")

    st.caption(
        "Bienvenue dans MaintiDoc, votre assistant "
        "intelligent de maintenance documentaire."
    )

    try:

        stats = get_statistics()

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Vecteurs textuels",
            stats["text_embeddings"]
        )

        col2.metric(
            "Vecteurs visuels",
            stats["image_embeddings"]
        )

        col3.metric(
            "PDF disponibles",
            len(list(PDF_DIR.glob("*.pdf")))
        )

        col4.metric(
            "Modèle LLM",
            OLLAMA_MODEL
        )

        st.success(
            "Connexion PostgreSQL opérationnelle."
        )

    except Exception as error:

        st.error(f"Erreur PostgreSQL : {error}")

    st.divider()

    st.subheader("Fonctionnalités")

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("### RAG multimodal")

        st.write(
            "Interroger des documents PDF contenant "
            "du texte, des images et des tableaux."
        )

        st.markdown("""
        - Recherche sémantique
        - Extraction documentaire
        - Recherche multimodale
        - Réponses avec citations
        - Visualisation des images pertinentes
        - Sélection des outils avec LangChain
        """)

    with col2:

        st.markdown("### Assistant agentique")

        st.write(
            "Consulter les équipements et préparer "
            "des tickets de maintenance."
        )

        st.markdown("""
        - Consultation des équipements
        - Historique des interventions via MCP
        - Consultation des tickets ouverts
        - Préparation des brouillons avec LangGraph
        - Validation humaine obligatoire
        - Création sécurisée des tickets
        """)

        st.info(
            "Module MCP et LangGraph intégré."
        )

    st.divider()

    st.subheader("Architecture technique")

    st.code("""
    Streamlit
        |
        +-- Assistant documentaire
        |       |
        |       +-- LangChain
        |       +-- RAG multimodal
        |       +-- Ollama / Qwen
        |       +-- PGVector
        |
        +-- Assistant de maintenance
                |
                +-- LangGraph
                +-- Human-in-the-loop
                +-- Client MCP
                +-- Serveur MCP
                +-- PostgreSQL
    """, language="text")


# ==================================================
# PAGE 2 : DOCUMENTS PDF
# ==================================================

elif page == "Documents PDF":

    st.title("Gestion des documents")

    st.caption(
        "Importer et indexer vos documents techniques."
    )

    uploaded_file = st.file_uploader(
        "Sélectionner un fichier PDF",
        type=["pdf"]
    )

    if uploaded_file is not None:

        safe_name = Path(uploaded_file.name).name

        pdf_path = PDF_DIR / safe_name

        st.write("Document :", safe_name)

        st.write(
            "Taille :",
            round(uploaded_file.size / 1024, 2),
            "Ko"
        )

        if st.button(
            "Indexer le document",
            type="primary"
        ):

            if pdf_path.exists():

                st.warning(
                    "Un fichier portant ce nom existe déjà. "
                    "Renommez le document avant de l'importer."
                )

            else:

                try:

                    with st.spinner(
                        "Extraction et indexation en cours..."
                    ):

                        pdf_path.write_bytes(
                            uploaded_file.getbuffer()
                        )

                        pipeline = load_pipeline()

                        result = pipeline.ingest_pdf(
                            pdf_path
                        )

                    st.success(
                        "Document indexé avec succès !"
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Chunks",
                        result["chunks"]
                    )

                    col2.metric(
                        "Images",
                        result["images"]
                    )

                    col3.metric(
                        "Tableaux",
                        result["tables"]
                    )

                except Exception as error:

                    st.error(
                        f"Erreur d'indexation : {error}"
                    )

    st.divider()

    st.subheader("Documents disponibles")

    pdf_files = sorted(PDF_DIR.glob("*.pdf"))

    if not pdf_files:

        st.info("Aucun document disponible.")

    for pdf in pdf_files:

        with st.expander(pdf.name):

            st.write(
                "Taille :",
                round(pdf.stat().st_size / 1024, 2),
                "Ko"
            )

            st.download_button(
                "Télécharger le PDF",
                data=pdf.read_bytes(),
                file_name=pdf.name,
                mime="application/pdf",
                key=f"download_{pdf.name}"
            )

            if st.button(
                "Indexer / Réindexer",
                key=f"index_{pdf.name}"
            ):

                try:

                    with st.spinner(
                        "Indexation en cours..."
                    ):

                        result = load_pipeline().ingest_pdf(
                            pdf
                        )

                    st.success(
                        "Indexation terminée."
                    )

                    st.json(result)

                except Exception as error:

                    st.error(str(error))


# ==================================================
# PAGE 3 : ASSISTANT RAG
# ==================================================

elif page == "Assistant RAG":

    st.title("Assistant documentaire")

    st.caption(
        "Posez vos questions sur les documents indexés."
    )

    if st.button("Effacer la conversation"):

        st.session_state.messages = []

        st.rerun()

    # ==============================================
    # AFFICHAGE DES SOURCES ET IMAGES
    # ==============================================

    def display_details(result):

        # Informations sur les outils LangChain

        selected_tools = result.get(
            "selected_tools", []
        )

        if selected_tools:

            with st.expander("Outils agentiques utilisés"):

                st.write(
                    "Outils sélectionnés :",
                    selected_tools
                )

                st.write(
                    "Outils proposés par le LLM :",
                    result.get("llm_tools", [])
                )

                st.write(
                    "Fallback utilisé :",
                    result.get("fallback_used", False)
                )

        # Sources documentaires

        with st.expander("Sources documentaires"):

            sources = result.get("sources", [])

            if not sources:

                st.info(
                    "Aucune source documentaire disponible."
                )

            for index, source in enumerate(
                sources,
                start=1
            ):

                metadata = source["metadata"]

                st.markdown(
                    f"**[S{index}] "
                    f"{metadata.get('source')} — "
                    f"Page {metadata.get('page')}**"
                )

                st.caption(
                    f"Type : {metadata.get('type')} | "
                    f"Similarité : "
                    f"{source['similarity']:.4f}"
                )

                st.write(source["content"])

                st.divider()

        # Images pertinentes

        with st.expander("Images pertinentes"):

            images = result.get("images", [])

            if not images:

                st.info("Aucune image disponible.")

            for index, image in enumerate(
                images,
                start=1
            ):

                metadata = image["metadata"]

                image_path = Path(
                    metadata.get("path", "")
                ).resolve()

                if (
                    image_path.is_file()
                    and image_path.is_relative_to(
                        IMAGE_DIR.resolve()
                    )
                ):

                    st.image(
                        str(image_path),
                        caption=(
                            f"[I{index}] "
                            f"{metadata.get('source')} — "
                            f"Page {metadata.get('page')}"
                        ),
                        width=450
                    )

                st.caption(
                    "Description automatique non vérifiée : "
                    + image["content"]
                )

                st.caption(
                    f"Similarité CLIP : "
                    f"{image['similarity']:.4f}"
                )

                st.divider()

    # ==============================================
    # AFFICHAGE DE L'HISTORIQUE
    # ==============================================

    for message in st.session_state.messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

            if "result" in message:

                display_details(message["result"])

    # ==============================================
    # TRAITEMENT D'UNE NOUVELLE QUESTION
    # ==============================================

    question = st.chat_input(
        "Posez votre question..."
    )

    if question:

        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):

            st.markdown(question)

        with st.chat_message("assistant"):

            try:

                with st.spinner(
                    "Analyse de la question et "
                    "sélection des outils..."
                ):

                    agent = load_agent()

                    result = agent.ask(question)

                st.markdown(result["answer"])

                display_details(result)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": result["answer"],
                    "result": result
                })

            except Exception as error:

                st.error(f"Erreur : {error}")


# ==================================================
# PAGE 4 : ASSISTANT AGENTIQUE
# ==================================================

elif page == "Assistant agentique":

    render_maintenance_page()