
from pathlib import Path

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter


# Load nutrition knowledge
BASE_DIR = Path(__file__).resolve().parent.parent
GUIDE_PATH = BASE_DIR / "data" / "nutrition_guide.txt"
def create_vector_store():
    with open(GUIDE_PATH, "r", encoding="utf-8") as file:
        text = file.read()

    # Split text into smaller chunks
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50
    )

    chunks = splitter.create_documents([text])

    # Convert text into embeddings
    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )

    # Store embeddings in FAISS
    vector_store = FAISS.from_documents(chunks, embeddings)

    return vector_store


# Create vector store once
vector_store = None


def retrieve_nutrition_info(question):
    global vector_store

    if vector_store is None:
        vector_store = create_vector_store()

    results = vector_store.similarity_search(question, k=3)

    return "\n".join([doc.page_content for doc in results])


if __name__ == "__main__":
    answer = retrieve_nutrition_info(
        "What are the benefits of eating fruits and vegetables?"
    )
    print(answer)
