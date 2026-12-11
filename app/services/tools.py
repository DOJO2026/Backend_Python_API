import json
from app.services.external_sources import search_general_knowledge
from app.services.rag import search_internal_documents

TOOLS_DEFINITION = [
    {
        "type": "function",
        "function": {
            "name": "buscar_documentos_internos",
            "description": (
                "SIEMPRE debe usarse como PRIMERA opción para buscar información en la base de "
                "conocimiento interna de la empresa (PDFs y documentos cargados, incluyendo "
                "documentación técnica, arquitectura, Java, Quarkus, MicroProfile, microservicios, "
                "guías y artículos internos). Úsala antes de recurrir a fuentes externas."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "La consulta de búsqueda, reformulada de forma clara y autocontenida.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "buscar_conocimiento_general",
            "description": (
                "Busca información externa en Wikipedia. USAR ÚNICAMENTE COMO RESPALDO después de "
                "haber ejecutado `buscar_documentos_internos` y comprobar que no hay resultados "
                "relevantes en la base interna, o para cultura general claramente ajena a los "
                "documentos (ej. '¿quién fue Einstein?', '¿qué es la fotosíntesis?'). "
                "NUNCA usar en el primer turno para temas técnicos o de software."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "El tema o pregunta a buscar en Wikipedia.",
                    }
                },
                "required": ["query"],
            },
        },
    },
]


def ejecutar_tool(nombre_tool: str, argumentos: dict) -> tuple[str, dict]:
    """Ejecuta la funcion Python correspondiente segun lo que decida el modelo."""
    if nombre_tool == "buscar_documentos_internos":
        resultado,tokens = search_internal_documents(argumentos["query"])
    elif nombre_tool == "buscar_conocimiento_general":
        resultado,tokens = search_general_knowledge(argumentos["query"])
    else:
        resultado = {"error": f"Tool desconocida: {nombre_tool}"}, {
            "prompt_tokens": 0,
            "completion_tokens":  0,
        }

    return json.dumps(resultado, ensure_ascii=False), tokens