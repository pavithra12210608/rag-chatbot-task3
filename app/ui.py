import streamlit as st
import requests

# Backend API URL
API_URL = "http://127.0.0.1:8000"

# Page configuration
st.set_page_config(
    page_title="RAG Chatbot",
    page_icon="📚",
    layout="wide"
)

# Custom styling
st.markdown("""
<style>
    .main {
        background-color: #f5f7fb;
    }
    .stButton > button {
        background-color: #0d9488;
        color: white;
        border-radius: 8px;
        border: none;
        padding: 8px 18px;
    }
    .stButton > button:hover {
        background-color: #0f766e;
        color: white;
    }
</style>
""", unsafe_allow_html=True)

# Application heading
st.title("📚 RAG Chatbot")
st.caption("Ask questions and get answers from your uploaded documents.")

# Session state for chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Sidebar: backend status and document upload
with st.sidebar:
    st.header("Document Assistant")

    try:
        health = requests.get(f"{API_URL}/health", timeout=3)
        if health.ok:
            st.success("Backend connected")
        else:
            st.warning("Backend returned an error")
    except requests.RequestException:
        st.error("Backend disconnected")
        st.caption("Start FastAPI in your VS Code terminal.")

    st.divider()
    st.subheader("Upload a document")

    uploaded_file = st.file_uploader(
        "Choose a PDF or TXT file",
        type=["pdf", "txt"]
    )

    if st.button("Upload document", use_container_width=True):
        if uploaded_file is None:
            st.warning("Please select a document first.")
        else:
            try:
                files = {
                    "file": (
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        uploaded_file.type or "application/octet-stream"
                    )
                }

                with st.spinner("Uploading and processing document..."):
                    response = requests.post(
                        f"{API_URL}/upload",
                        files=files,
                        timeout=180
                    )

                if response.ok:
                    result = response.json()
                    st.success(result.get("message", "Upload successful."))
                    st.json(result)
                else:
                    st.error(f"Upload failed: {response.text}")

            except requests.RequestException as error:
                st.error(f"Could not connect to the backend: {error}")

    st.divider()
    st.caption("Powered by FastAPI, ChromaDB and Gemini")

# Display previous chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

        if message.get("sources"):
            with st.expander("View sources"):
                for source in message["sources"]:
                    st.write(
                        f"**File:** {source.get('filename', 'Unknown')} | "
                        f"**Chunk:** {source.get('chunk_index', 'Unknown')} | "
                        f"**Distance:** {source.get('distance', 'N/A')}"
                    )

# Chat input
question = st.chat_input("Ask a question about your documents...")

if question:
    st.session_state.messages.append(
        {"role": "user", "content": question}
    )

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching documents and generating an answer..."):
                response = requests.post(
                    f"{API_URL}/chat",
                    json={"question": question},
                    timeout=180
                )

            if response.ok:
                result = response.json()
                answer = result.get("answer", "No answer was returned.")
                sources = result.get("sources", [])

                st.markdown(answer)

                if sources:
                    with st.expander("View sources"):
                        for source in sources:
                            st.write(
                                f"**File:** {source.get('filename', 'Unknown')} | "
                                f"**Chunk:** {source.get('chunk_index', 'Unknown')} | "
                                f"**Distance:** {source.get('distance', 'N/A')}"
                            )

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "sources": sources
                    }
                )
            else:
                error_message = f"API error ({response.status_code}): {response.text}"
                st.error(error_message)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error_message}
                )

        except requests.RequestException as error:
            error_message = f"Could not connect to FastAPI: {error}"
            st.error(error_message)
            st.session_state.messages.append(
                {"role": "assistant", "content": error_message}
            )