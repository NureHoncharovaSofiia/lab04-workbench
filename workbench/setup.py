import os
from pathlib import Path

from dotenv import load_dotenv

from app.agent import live_model
from kb.config import load_config
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools, build_tools

from .scripted import ScriptedLlm
from .service import Workbench
from .storage import Journal

DEMO_CODE = "def mean(values):\n    return sum(values) / len(values)"


class DemoAssistant(ScriptedLlm):
    async def generate_content_async(self, llm_request, stream=False):
        from google.adk.models.llm_response import LlmResponse
        from google.genai import types

        for content in reversed(llm_request.contents):
            for part in content.parts or []:
                if part.function_response:
                    yield LlmResponse(content=types.Content(role="model", parts=[
                        types.Part(text="Під час рев’ю перевірте коректність і супровід коду. "
                                        "Зауваження прив’язуйте до рядків. Докладніше в нотатці «Якість коду».")
                    ]))
                    return
        question = llm_request.contents[-1].parts[-1].text
        yield LlmResponse(content=types.Content(role="model", parts=[
            types.Part.from_function_call(name="search_knowledge", args={"query": question})
        ]))


def demo_service(vault, database):
    import chromadb

    store = KnowledgeStore(HashEmbedder(), "demo_kb", client=chromadb.EphemeralClient())
    index_vault(vault, store)
    tools = KnowledgeTools(store, vault, top_k=2, max_distance=0.95)
    model = ScriptedLlm(model="scripted-demo", script={
        "автор рев’ю": [{"summary": "Демонстраційне рев’ю функції mean.",
                        "findings": [{"line": 2, "severity": "high",
                                      "problem": "Ділення на нуль для порожньої послідовності.",
                                      "recommendation": "Перед діленням перевірити кількість елементів."}]}],
        "критик коректності": [{"comments": []}],
        "критик супроводу": [{"comments": []}],
        "головний рецензент": [{"decision": "APPROVE", "comments": []}],
    })
    return Workbench(tools, model, DemoAssistant(model="scripted-demo"), Journal(database),
                     vault.name, "demo")


def live_service():
    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError("Додайте GEMINI_API_KEY і шляхи до бази знань у .env.")
    cfg = load_config()
    if not (cfg.chroma_path / "chroma.sqlite3").is_file():
        raise ValueError("Індекс Chroma не знайдено. Перевірте CHROMA_PATH або виконайте індексацію ЛР 2.")
    tools = build_tools()
    if not tools.store.count():
        raise ValueError("Колекція Chroma порожня. Перевірте KB_COLLECTION і шлях до індексу.")
    model = live_model()
    return Workbench(tools, model, model, Journal(Path("workbench.db")),
                     os.getenv("OBSIDIAN_VAULT_NAME", cfg.vault_path.name), "live")
