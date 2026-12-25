# Generative AI & LangChain — Hands-on Learning

A practical, continuously evolving workspace for learning **Generative AI, LLM application development, retrieval, embeddings, vector databases, and AI-powered applications** with Python.

This repository brings together notebooks, experiments, and implementation exercises as I explore the components behind modern LLM applications. It is intended for developers and learners who want to understand concepts by reading code and running experiments.

> **Learning in progress:** The repository evolves as new topics and experiments are added. Not every dependency listed in `requirements.txt` represents a finished project or a module that is covered in every environment.

---

## What you'll find here

The repository focuses on the building blocks used to create LLM-powered applications:

| Area | What you can explore |
|---|---|
| **LangChain fundamentals** | Connecting models, prompts, document workflows, and application components |
| **LLM integrations** | Working with hosted model APIs and local models |
| **Ollama** | Running local language models and generating embeddings |
| **Data ingestion** | Loading content from PDFs, text files, websites, and other sources |
| **Text splitting** | Breaking large documents into useful chunks, including recursive and format-aware splitting |
| **Hugging Face** | Using pretrained models and sentence-transformer embeddings |
| **Embeddings** | Turning text into numerical vectors for semantic retrieval |
| **Vector stores** | Exploring FAISS, Chroma, and Pinecone-related tooling |
| **Retrieval and RAG foundations** | Connecting document retrieval with LLM-based question answering |
| **Application development** | Experimenting with Streamlit and FastAPI-based Python applications |
| **Supporting tools** | Jupyter, environment configuration, and API integrations |

The exact notebooks and implementation details may change as the repository grows. Check the folders and notebook names to see what is currently available.

## Learning path

If you're new to these topics, this order provides a useful progression:

1. **Python and environment setup** — virtual environments, packages, Jupyter, and environment variables.
2. **LLM fundamentals** — model providers, chat models, prompts, and model responses.
3. **LangChain basics** — model integrations, prompt templates, and reusable application components.
4. **Data ingestion** — load PDFs, text, and web content.
5. **Text splitting** — understand chunk size, overlap, and document-aware splitting.
6. **Embeddings** — learn how text is represented as vectors.
7. **Vector search** — experiment with similarity search and vector stores such as FAISS, Chroma, and Pinecone.
8. **RAG foundations** — retrieve relevant context and use it to ground an LLM response.
9. **Application development** — expose experiments through interfaces or APIs using Streamlit or FastAPI.

You can also jump directly to an individual notebook if you already understand its prerequisites.

## Technology stack

- **Language:** Python
- **LLM framework:** LangChain and related integrations
- **Model ecosystems:** Hugging Face, Ollama, and API-based providers
- **Embeddings:** Sentence Transformers, Hugging Face, and Ollama integrations
- **Vector search / storage:** FAISS, Chroma, and Pinecone tooling
- **Document processing:** LangChain Community loaders, PyPDF, PyMuPDF, Beautiful Soup
- **Application tools:** Streamlit, FastAPI, Uvicorn
- **Research and data sources:** Arxiv, Wikipedia, and web content loaders
- **Development environment:** Jupyter Notebook, IPython Kernel, and Python virtual environments

The specific package required depends on the notebook or experiment you want to run.

---

## Getting started

### 1. Clone the repository

```bash
git clone https://github.com/Vinay980/Gen-AI.git
cd Gen-AI
```

### 2. Create a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

Upgrade pip and install the packages listed in the repository:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The requirements file contains integrations used across different experiments, so installation can take time and some packages may not be needed for a particular notebook. If you are working on one experiment, install and maintain only the dependencies it needs in a dedicated environment where practical.

### 4. Configure environment variables

Copy `.env.example` to a local `.env` file and add credentials only for the services you intend to use.

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

The current template includes optional variables for integrations such as OpenAI, LangSmith, Hugging Face, and Groq. A notebook may require only one of these—or none when using a local model. Check the notebook's code to confirm the exact variable it reads.

**Security:** Never commit your real `.env` file, API keys, or access tokens. Keep `.env.example` limited to placeholder values.

### 5. Start Jupyter

If Jupyter is not already installed in your environment:

```bash
pip install jupyter
```

Start it:

```bash
jupyter notebook
```

Open a notebook, read its introductory comments, and execute the cells in order.

---

## Working with local models using Ollama

Some experiments use Ollama to run models on your own machine.

1. Install [Ollama](https://ollama.com/).
2. Pull a chat model. For example:

   ```bash
   ollama pull llama3.2:1b
   ```

3. For embedding experiments, pull an embedding model:

   ```bash
   ollama pull nomic-embed-text
   ```

4. Ensure the Ollama application is running.
5. Confirm that the model name in your notebook matches the model you downloaded.

Local inference does not require a hosted model API key, but performance depends on available RAM, CPU, and GPU resources.

## Working with vector stores

Vector stores help organize embeddings and retrieve semantically relevant content.

- **FAISS:** Useful for learning local vector similarity search.
- **Chroma:** A vector database option for storing and retrieving embeddings.
- **Pinecone:** A managed vector database; experiments using its hosted service may require a Pinecone account and API credentials.

The integrations are not interchangeable in every notebook. Follow the configuration and index setup shown in the relevant experiment.

## Repository configuration

- `requirements.txt` contains Python packages used across the learning workspace.
- `.env.example` documents optional environment variable names.
- `.gitignore` excludes local secrets, virtual environments, Python cache files, and Jupyter checkpoints.

If a notebook reports a missing module, activate the intended virtual environment and install the package used by that notebook. Also verify that your Jupyter kernel is using the same Python environment.

## Troubleshooting

| Problem | What to check |
|---|---|
| `ModuleNotFoundError` | Activate the correct environment and install the missing package into that environment. |
| Notebook uses the wrong Python | Select the virtual environment's Jupyter kernel. |
| API authentication error | Check the required variable name, API key, account access, and local `.env` loading. |
| Ollama connection error | Confirm Ollama is running and the requested model has been pulled. |
| Embedding or vector-store error | Verify the embedding model, package integration, index configuration, and package versions. |
| Package installation conflict | Use a fresh virtual environment and install only the dependencies needed for the experiment. |

Because the Python and LangChain ecosystem changes quickly, older notebooks may need small code or dependency updates. Check the package documentation when an API has changed.

## How to use this repository

1. Choose a topic or notebook that matches your current level.
2. Read the imports and comments before running the cells.
3. Execute cells in sequence and inspect intermediate outputs.
4. Change a small part of the example and observe what happens.
5. Record package versions and configuration when an experiment works.
6. Build on the concepts to create your own applications.

## Useful resources

- [LangChain Documentation](https://docs.langchain.com/)
- [Hugging Face Documentation](https://huggingface.co/docs)
- [Ollama Documentation](https://docs.ollama.com/)
- [FAISS](https://github.com/facebookresearch/faiss)
- [Chroma Documentation](https://docs.trychroma.com/)
- [Pinecone Documentation](https://docs.pinecone.io/)
- [Streamlit Documentation](https://docs.streamlit.io/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)

## Author

**Vinay Kumar Mahto**

- GitHub: [@Vinay980](https://github.com/Vinay980)
- Portfolio: [vinaykumarmahto.vercel.app](https://vinaykumarmahto.vercel.app)
- LinkedIn: [Vinay Kumar Mahto](https://www.linkedin.com/in/vinay980/)

---

If you're learning Generative AI too, feel free to explore the notebooks, experiment with the code, and use the repository as a practical reference.

**Learn the concepts. Build with code. Improve through experimentation.** 🚀
