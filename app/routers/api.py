import json
import re
import requests
import io
import pyodbc
from fastapi import APIRouter, FastAPI, HTTPException, Path
from typing import List, Optional
from app.core.config import settings
from app.db.get_conversations import get_list_conversations
from app.db.get_conversation import get_conversation
from app.db.get_messages import get_list_messages_by_conversation
from app.db.get_user import get_user
from app.db.save_chat_transaction import save_chat_transaction
from app.db.save_user import save_user
from app.db.get_list_users import get_list_users
from app.db.get_user_profile import get_user_profile
from app.db.delete_user import delete_user
from app.schemas.chat import AssistantMessage, ChatRequest, ChatMessage, ModelCard, RagCitation, RepositoryDocItem, UserMessage, UserProfile
from app.services.metadata import UI_METADATA
from app.services.response import response
from app.services.llm import get_chat_with_tools, get_chat
from app.services import prompts
from app.services.human_review import PENDING_CONFIRMATIONS, TOOLS_REQUIRING_CONFIRMATION, parse_confirmation
from app.services.guardrail import reload_guardrail, BLOCKED_PATTERNS, check_trip_wire, GUARDRAIL_MESSAGE
from app.services.tools import TOOLS_DEFINITION, ejecutar_tool
from azure.storage.blob import BlobServiceClient
from azure.identity import DefaultAzureCredential
from azure.mgmt.cognitiveservices import CognitiveServicesManagementClient
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
from app.core.config import settings
from pypdf import PdfReader
import tiktoken

router = APIRouter()

@router.get("/health")
def health():
    return {"status": "ok"}

@router.post("/guardrail/reload")
def guardrail_reload():
    """Recarga blocked_words.txt en caliente, sin reiniciar el servidor."""
    reload_guardrail()
    return {"status": "reloaded", "patterns_loaded": len(BLOCKED_PATTERNS)}

@router.get("/api/v1/fuentes")
def get_internal_sources():
    try:
        service = BlobServiceClient.from_connection_string(
            settings.azure_storage_connection_string)
        cont = service.get_container_client(settings.azure_storage_container)

        if cont:
            list_docs: List[dict] = []
            for i, blob in enumerate(cont.list_blobs(include=["metadata"]), start=1):
                id = f"src-{i}"
                file_name = blob.name
                metadata = blob.metadata or {}
                category = metadata.get("category", "General")
                file_size = blob.size
                # Formatear el tamaño en una unidad legible (MB o KB)
                file_size_formatted = f"{file_size / (1024 * 1024):.2f} MB" if file_size > 1024 * \
                    1024 else f"{file_size / 1024:.2f} KB"
                date_updated = blob.last_modified.strftime(
                    "%Y-%m-%d") if blob.last_modified else "Desconocida"
                chunks = int(metadata.get("chunks", 0))
                embedding_model = metadata.get(
                    "embeddingModel", settings.azure_oai_embedding_deployment)
                description = metadata.get(
                    "description", "Documento extraído de Blob Storage.")

                list_docs.append(RepositoryDocItem(
                    id=id,
                    title=file_name,
                    category=category,
                    size=file_size_formatted,
                    updated_at=date_updated,
                    chunks=chunks,
                    embedding_model=embedding_model,
                    description=description
                ))
            return {
                "success": True,
                "data": {
                    "totalDocuments": len(list_docs),
                    "documents": list_docs
                }
            }

        else:
            return {"success": False, "data": "Contenedor no accesible"}

    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))


@router.get("/api/v1/fuentes/citas/{file_name:path}")
def get_source_detail(
    file_name: str = Path(..., description="Nombre o ruta del archivo en Blob Storage")
):
    try:
        enc = tiktoken.get_encoding("cl100k_base")
        service = BlobServiceClient.from_connection_string(
            settings.azure_storage_connection_string
        )
        blob_client = service.get_container_client(
            settings.azure_storage_container
        ).get_blob_client(file_name)

        if not blob_client.exists():
            raise HTTPException(
                status_code=404,
                detail=f"No se encontró el documento '{file_name}' en Blob Storage.",
            )

        props = blob_client.get_blob_properties()
        metadata = props.metadata or {}

        # Total de páginas
        total_pages = metadata.get("totalPages") or metadata.get("totalDocumentPages")
        if total_pages is None:
            pdf_bytes = blob_client.download_blob().readall()
            total_pages = len(PdfReader(io.BytesIO(pdf_bytes)).pages)
        total_pages = int(total_pages)

        # Buscar sin $filter en 'title' y filtrar en Python
        safe_query = file_name.replace('"', '\\"')
        search = SearchClient(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
            credential=AzureKeyCredential(settings.azure_search_key),
        )

        results = search.search(
            search_text=f'"{safe_query}"',
            select=["chunk_id", "parent_id", "chunk", "title"],
            top=1000,
        )

        chunks = [
            c
            for c in results
            if (c.get("title") == file_name)
            or (file_name in (c.get("title") or ""))
            or (file_name in (c.get("parent_id") or ""))
        ]
        chunks.sort(key=_chunk_sort_key)

        category = metadata.get("category", "General")
        embedding_model = metadata.get(
            "embeddingModel", settings.azure_oai_embedding_deployment
        )

        # Síntesis a partir de los chunks del documento
        all_contents = [(c.get("chunk") or "").strip() for c in chunks if (c.get("chunk") or "").strip()]
        total_tokens = sum(len(enc.encode(text)) for text in all_contents)

        first_chunk = chunks[0] if chunks else {}
        first_chunk_id = first_chunk.get("chunk_id")
        first_text = all_contents[0] if all_contents else ""

        # Contexto sintetizado (primeros bloques unidos, acotado para no devolver un texto gigante)
        synthesized_context = "\n\n".join(all_contents[:3])[:2000] if all_contents else None
        snippet = first_text[:300] if first_text else None
        
        ragCitation = RagCitation(
            id=first_chunk_id or f"{file_name}-summary",
            title= first_chunk.get("title") or file_name,
            page=first_chunk.get("page") or None,
            snippet=snippet,
            confidence=None,
            category=category,
            chunkId=first_chunk_id,
            cosine_similarity=None,
            tokens_count=total_tokens,
            embedding_model=embedding_model,
            total_document_pages=total_pages,
            surrounding_context=synthesized_context
        )

        return {
            "success": True,
            "data": ragCitation,
        }

    except HTTPException:
        raise
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))
    
    
def _chunk_sort_key(doc: dict):
    chunk_id = doc.get("chunk_id") or ""
    match = re.search(r"(\d+)$", chunk_id)
    return (int(match.group(1)) if match else float("inf"), chunk_id)
    

@router.post("/api/v1/chat/messages",response_model=ChatMessage, response_model_by_alias=True)
def chat(req: ChatRequest):
    #model = req.model_id or settings.azure_oai_deployment
    model = settings.azure_oai_deployment
    #req.model_id=model
    user_message: UserMessage = UserMessage()
    user_message.request = req
    conv_id = user_message.request.conversation_id
    assistant_message: AssistantMessage= AssistantMessage()
    print("1")
    try:
        if conv_id is not None:
            if conv_id<=0:
                answer = "Petición inválida"
                return response(conv_id, answer, model)
            if get_conversation(conv_id) is None:
                answer = f"No se encontró la conversación con ID: {conv_id}"
                return response(conv_id, answer, model)
            
        print(f"conv_id={conv_id}, pendientes={list(PENDING_CONFIRMATIONS.keys())}")
       # --- Guardarraíl: corre ANTES de cualquier otra cosa ---
        if check_trip_wire(req.content):
            PENDING_CONFIRMATIONS.pop(conv_id, None)
            assistant_message.response =response(conv_id=conv_id, answer=GUARDRAIL_MESSAGE, model=model, blocked=True)
            save_chat_transaction(user_message, assistant_message)
            print("2")
            return assistant_message.response

        # --- ¿Esta sesión tiene una tool esperando confirmación S/N? ---
        if conv_id in PENDING_CONFIRMATIONS:
            confirmado = parse_confirmation(req.content)
            pendiente = PENDING_CONFIRMATIONS[conv_id]
            print("3")

            if confirmado is None:
                assistant_message.response= response(
                    conv_id,
                    f"No entendí tu respuesta. {pendiente['pregunta_confirmacion']}",
                    model,
                    confirmacion=True,
                    herramientas=pendiente["herramientas_pendientes"]
                    
                )
                print("4")
                save_chat_transaction(user_message, assistant_message)
                return assistant_message.response

            PENDING_CONFIRMATIONS.pop(conv_id)
            if not confirmado:
                answer = "De acuerdo, no realicé esa búsqueda. ¿Hay algo más en lo que te pueda ayudar?"
                assistant_message.response = response(conv_id, answer, model)
                save_chat_transaction(user_message, assistant_message)
                print("5")
                return assistant_message.response
            
            # Confirmado -> ahora sí ejecutamos las tool_calls pendientes
            messages = pendiente["messages"]
            fuentes_usadas: List[str] = []
            herramientas_usadas: List[str] = pendiente["herramientas_pendientes"]
            for tool_call in pendiente["tool_calls"]:
                argumentos = json.loads(tool_call.function.arguments)
                resultado_json, _ = ejecutar_tool(tool_call.function.name, argumentos)
                resultado_dict = json.loads(resultado_json)

                if "fuentes" in resultado_dict:
                    fuentes_usadas.extend(resultado_dict["fuentes"])
                elif "fuente" in resultado_dict:
                    fuentes_usadas.append(resultado_dict["fuente"])

                print("6")
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": resultado_json,
                    }
                )
                
            print("7")
            response_message, tokens = get_chat(model, req.temperature, messages)
            user_message.tokens+=tokens["prompt_tokens"]
            assistant_message.tokens+=tokens["completion_tokens"]
            answer = response_message.content
            assistant_message.response= response(
                 conv_id, answer, model,
                 fuentes=fuentes_usadas, herramientas=herramientas_usadas
            )
            print("8")
            save_chat_transaction(user_message, assistant_message)
            return assistant_message.response

        # --- Flujo normal: no hay nada pendiente para esta sesión ---
        print("9")
        messages = [{"role": "system", "content": prompts.SYSTEM_PROMPT}]
        messages.append({"role": "user", "content": req.content})
        response_message, tokens = get_chat_with_tools(model, req.temperature, messages, TOOLS_DEFINITION)
        user_message.tokens+=tokens["prompt_tokens"]
        assistant_message.tokens+=tokens["completion_tokens"]
        fuentes_usadas: List[str] = []
        herramientas_usadas: List[str] = []
        print("10")
        print("10. response_message:", str(response_message))
        if response_message.tool_calls:
            nombres_tools = [
                tc.function.name for tc in response_message.tool_calls]
            # ¿Alguna de las tools requiere confirmación S/N antes de ejecutarse?
            if any(n in TOOLS_REQUIRING_CONFIRMATION for n in nombres_tools):
                # IMPORTANTE: Usamos .model_dump() para guardarlo como diccionario plano
                messages.append(
                    response_message.model_dump(exclude_unset=True))
                print("11")
                primer_call = response_message.tool_calls[0]
                primer_arg = json.loads(primer_call.function.arguments)
                consulta = primer_arg.get("query", req.content)
                pregunta_confirmacion = (
                    f'Para responder eso necesito consultar una fuente externa '
                    f'("{consulta}"). ¿Deseas que la consulte? Responde S/N.'
                )
                
                print("12")
                assistant_message.response= response(
                                    conv_id=conv_id,
                                    answer=pregunta_confirmacion,
                                    model=model,
                                    herramientas=nombres_tools,
                                    confirmacion=True
                                )
                print("13")
                conv_id=save_chat_transaction(user_message, assistant_message)
                PENDING_CONFIRMATIONS[conv_id] = {
                    "messages": messages,
                    "tool_calls": response_message.tool_calls,
                    "herramientas_pendientes": nombres_tools,
                    "pregunta_original": req.content,
                    "pregunta_confirmacion": pregunta_confirmacion,
                }
                if not assistant_message.response.conversation_id: assistant_message.response.conversation_id= conv_id
                return assistant_message.response
            

            print("14")
            # docs internos
            messages.append(response_message.model_dump(exclude_unset=True))
            for tool_call in response_message.tool_calls:
                nombre_tool = tool_call.function.name
                argumentos = json.loads(tool_call.function.arguments)
                herramientas_usadas.append(nombre_tool)
                resultado_json, tokens = ejecutar_tool(nombre_tool, argumentos)
                user_message.tokens+=tokens["prompt_tokens"]
                resultado_dict = json.loads(resultado_json)

                print("15")
                if "fuentes" in resultado_dict:
                    fuentes_usadas.extend(resultado_dict["fuentes"])
                elif "fuente" in resultado_dict:
                    fuentes_usadas.append(resultado_dict["fuente"])

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": resultado_json,
                    }
                )

            final_response, tokens = get_chat(model, req.temperature, messages)
            user_message.tokens+=tokens["prompt_tokens"]
            assistant_message.tokens+=tokens["completion_tokens"]

            answer = final_response.content or ""
            
        else:
            answer = response_message.content
        
        assistant_message.response = response(
            conv_id,answer, model,
            fuentes=fuentes_usadas, herramientas=herramientas_usadas,
        )
        conv_id=save_chat_transaction(user_message, assistant_message)
        print("17")
        if not assistant_message.response.conversation_id:  
                            assistant_message.response.conversation_id= conv_id
        return assistant_message.response
    
    except pyodbc.Error as db_ex:
        raise HTTPException(
            status_code=503, detail=f'Error en base de datos: {str(db_ex)}')
    except requests.HTTPError as ex:
        raise HTTPException(
            status_code=502, detail=f"Error en una herramienta externa: {ex}")
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))


@router.get("/api/v1/chat/conversations")
def get_conversations(archived: bool | None = None,
                       category: str | None = None,
                       search: str | None = None):
    try:
        return get_list_conversations(archived, category, search)
    except pyodbc.Error as db_ex:
        raise HTTPException(
                status_code=503, detail=f'Error en base de datos: {str(db_ex)}')
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))
    
@router.get("/api/v1/chat/conversations/{id}/messages")
def get_messages_by_conversation(id: str):
    try:
        return get_list_messages_by_conversation(id)
    except pyodbc.Error as db_ex:
        raise HTTPException(
                    status_code=503, detail=f'Error en base de datos: {str(db_ex)}')
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))
    
    
@router.post("/api/v1/usuario")
def save_data_user(req: UserProfile):
    try:
        save_user(req)
        message = "Usuario actualizado correctamente." if req.id else "Usuario creado correctamente."
        return {"success": True, "message": message}
        
    except pyodbc.Error as db_ex:
        raise HTTPException(status_code=503, detail=f'Error en base de datos: {str(db_ex)}')
    except Exception as ex:
        raise HTTPException(status_code=500, detail=f'Ocurrió un error: {str(ex)}')

@router.get("/api/v1/list/usuarios")
def get_list_data_users():
    try:
        return get_list_users()
    except pyodbc.Error as db_ex:
        raise HTTPException(
                        status_code=503, detail=f'Error en base de datos: {str(db_ex)}')
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))
  
@router.get("/api/v1/estados/usuarios/{search}")
def get_data_user_profile(
    search: str = Path(..., description="Nombre o DNI")
    ):
    try:
        return get_user_profile(search)
    except pyodbc.Error as db_ex:
        raise HTTPException(
                        status_code=503, detail=f'Error en base de datos: {str(db_ex)}')
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))  

@router.delete("/api/v1/usuario/{id}")
def cancel_user(id: int):
    try:
        if id <= 0:
            return {"success": False, "message": "ID de usuario inválido."}
        if get_user(id) is None:
            return {"success": False, "message": f"Usuario con {id} no encontrado."}
        delete_user(id)
        return {"success": True, "message": "Usuario anulado con éxito."}
        
    except pyodbc.Error as db_ex:
        raise HTTPException(status_code=503, detail=f'Error en base de datos: {str(db_ex)}')
    except Exception as ex:
        raise HTTPException(status_code=500, detail=f'Ocurrió un error: {str(ex)}') 
        
@router.get("/api/v1/estados/modelos")
def get_models():
    try:
        subscription_id = settings.azure_subscription_id
        resource_group_name = settings.azure_resource_group
        account_name = settings.azure_oai_account_name

        credential = DefaultAzureCredential()
        client = CognitiveServicesManagementClient(credential,subscription_id)

        deployments = list(
            client.deployments.list(
                resource_group_name=resource_group_name,
                account_name=account_name
            )
        )
        
        response: list[ModelCard] = []
        for deployment in deployments:
            deployment_name = deployment.name
            props=deployment.properties
            model_info=getattr(props, 'model', None) if props else None
            model_name=getattr(model_info,'name',None) if model_info else None
            model_version=getattr(model_info,'version',None) if model_info else None
            provisioning_state=getattr(props,'provisioning_state',None) if props else None

            meta= UI_METADATA.get(deployment_name) or UI_METADATA.get(model_name) or {}
            response.append(
                ModelCard(
                    id=deployment_name,
                    name=meta.get("name", model_name or deployment_name),
                    model_name=model_name or deployment_name,
                    version=str(model_version) if model_version else None,
                    status= str(provisioning_state) if provisioning_state else None,
                    tagline=meta.get(
                        "tagline",
                        f"Implementación {deployment_name} ({model_name}).",
                    ),
                    context_window=meta.get("contextWindow", "No especificado"),
                    badge=meta.get("badge", "Disponible"),
                    badge_color=meta.get("badgeColor", "text-slate-400 bg-slate-500/10 border-slate-500/20"),
                    is_recommended=meta.get("isRecommended", False)
                )
            )
            
        return response
            
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))
    
    
