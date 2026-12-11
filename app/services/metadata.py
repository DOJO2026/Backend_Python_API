# ---- Metadatos propios (Azure no los entrega) ----

UI_METADATA: dict = {
    "gpt-4.1-mini": {
        "name": "GPT-4.1 mini",
        "tagline": "Rápido y eficiente para chat, razonamiento ligero, extracción y herramientas.",
        "contextWindow": "1M tokens",
        "badge": "Recomendado",
        "badgeColor": "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
        "isRecommended": True,
    },
    "text-embedding-ada-002": {
        "name": "Text Embedding Ada 002",
        "tagline": "Generación de embeddings vectoriales para búsqueda semántica y RAG.",
        "contextWindow": "8,191 tokens",
        "badge": "Embeddings",
        "badgeColor": "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
        "isRecommended": False,
    },
}

DEFAULT_META : dict= {
    "name": "",
    "tagline": "Modelo implementado en Azure Foundry.",
    "contextWindow": "N/D",
    "badge": "Modelo",
    "badgeColor": "text-slate-400 bg-slate-500/10 border-slate-500/20",
    "isRecommended": False,
}