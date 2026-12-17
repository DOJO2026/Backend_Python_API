from pydantic import BaseModel, ConfigDict, Field
from typing import Dict, Literal, Optional,List,TypeVar,Generic

class _Base(BaseModel):
    # Permite construir con nombres snake_case (conversation_id=...) y
    # serializar con alias camelCase (conversationId) hacia el frontend.
    model_config = ConfigDict(populate_by_name=True)
    
T= TypeVar("T")

class ErrorDetail(_Base):
    code: str
    message: str

class ApiResponse(_Base,Generic[T]):
    success: bool= True
    data: Optional[T]=None
    error: Optional[ErrorDetail]=None    

class ChatConversation(_Base):
    id: str
    title: str
    updated_at: str = Field(..., alias="updatedAt")
    date_group: Optional[Literal["Hoy", "Ayer", "Últimos 7 días", "Mes anterior"]] = Field(
        None, alias="dateGroup"
    )
    pinned: Optional[bool] = False
    archived: Optional[bool] = False
    message_count: Optional[int] = Field(0, alias="messageCount")
    category: Optional[
        Literal[
            "Legal", "Operaciones", "Ciberseguridad", "Finanzas", "General",
            "Observabilidad", "Infraestructura", "Bases de Datos",
        ]
    ] = None
    model_used: Optional[str] = Field(None, alias="modelUsed")
    cited_sources_count: Optional[int] = Field(0, alias="citedSourcesCount")
    tokens_used: Optional[int] = Field(0, alias="tokensUsed")
    positive_feedback_count: Optional[int] = Field(0, alias="positiveFeedbackCount")

class MessageSource(_Base):
    title: Optional[str] = None
    url: Optional[str] = None

class ClaimDetails(_Base):
    claim_number: str = Field(..., alias="claimNumber")
    status: str
    description: Optional[str] = None
    policy_number: Optional[str] = Field(None, alias="policyNumber")
    
class ChatMessage(_Base):
    conversation_id: Optional[int] = Field(None, alias="conversationId")
    role: Literal["user", "assistant"]
    content: str
    timestamp: str
    sources: Optional[List[MessageSource]] = None
    status: Optional[Literal["sending", "thinking", "streaming", "complete", "error"]] = None
    feedback: Optional[Literal["up", "down"]] = None
    model_used: Optional[str] = Field(None, alias="modelUsed")
    interactive_type: Optional[
        Literal[
            "claim_prompt_request",
            "claim_ask_attachment",
            "claim_uploader",
            "claim_scanned_result",
            "tool_confirmation",  # NUEVO: pregunta S/N antes de ejecutar una tool
        ]
    ] = Field(None, alias="interactiveType")
    claim_details: Optional[ClaimDetails] = Field(None, alias="claimDetails")
    # NUEVOS: reemplazan a blocked y herramientas_usadas del ChatResponse viejo
    blocked: Optional[bool] = False
    tools_used: Optional[List[str]] = Field(None, alias="toolsUsed")

class ChatRequest(_Base):
    conversation_id: Optional[int] = Field(default=None, alias="conversationId")
    content: str
    #model_id: Optional[str] = Field(None, alias="modelId")
    temperature: float = Field(0.5)
    reasoning_depth: str = Field("standard", alias="reasoningDepth")
    stream: bool = True
    attached_docs: Optional[List[str]] = Field(None, alias="attachedDocs")
    
class UserMessage:
    request: ChatRequest
    tokens: int=0
    
class AssistantMessage:
    response: ChatMessage
    tokens: int=0
    
class RepositoryDocItem(_Base):
    id: str
    title: str
    category: str
    size: str
    updated_at: str= Field(..., alias="updatedAt")
    chunks: int
    embedding_model: str = Field(...,alias="embeddingModel")
    description: str
    
class RagCitation(_Base):
  id: str
  title: str
  page: Optional[int]=None
  snippet: str=Field("El copiloto DOJO AI analiza las necesidades del negocio en tiempo real.",alias="snippet")
  confidence: Optional[float]=None
  category: Optional[str]=None
  chunk_id: Optional[str]=Field(None,alias="chunkId")
  cosine_similarity: Optional[float]=Field(None,alias="cosineSimilarity")
  tokens_count: int=Field(0,alias="tokensCount")
  embedding_model: str=Field(...,alias="embeddingModel")
  total_document_pages: Optional[int]=Field(None,alias="totalDocumentPages")
  surrounding_context: str=Field(
    """
        El copiloto DOJO AI monitorea y procesa continuamente la información del negocio, 
        identificando patrones, evaluando indicadores clave y detectando oportunidades o 
        necesidades operativas en tiempo real. Esto le permite ofrecer recomendaciones contextualizadas 
        y apoyar la toma de decisiones estratégicas de manera oportuna.
    """
      ,alias="surroundingContext")

class UserProfile(_Base):
    id: Optional[int]=Field(None,alias="id")
    name: str
    last_name: str=Field(...,alias="lastName")
    dni: str
    role: str
    email: str
    department: str
    avatar_initials: Optional[str]=Field(None,alias="avatarInitials")
    avatar_url: Optional[str]=Field(None,alias="avatarUrl")
    status: str=Field("active",alias="status")
    tokens_quota: int=Field(...,alias="tokensQuota")
    quota_percent: Optional[float]=Field(None,alias="quotaPercent")
    permissions: list[str]=Field(["infra:read"],alias="permissions")
    preferences: Dict=Field({}, alias="preferences")
  
class UserProfileDto(_Base):
    full_name:str=Field(...,alias="name")
    role: str
    email: str
    department: str
    avatar_initials: Optional[str]=Field(None,alias="avatarInitials")
    avatar_url: Optional[str]=Field(None,alias="avatarUrl")
    status: str
    tokens_used: int=Field(...,alias="tokensUsed")
    tokens_quota: int=Field(...,alias="tokensQuota")
    quota_percent: Optional[float]=Field(None,alias="quotaPercent")
    permissions: list[str]=Field(["infra:read"],alias="permissions")
    preferences: Dict=Field({}, alias="preferences")     

class ModelCard(_Base):
    id: str
    name: str
    model_name: str=Field(..., alias="modelName")
    version: Optional[str] = None
    status: Optional[str] = None
    tagline: str
    context_window: str=Field(..., alias="contextWindow")
    badge: str
    badge_color: str=Field(..., alias="badgeColor")
    is_recommended: bool=Field(...,alias="isRecommended")

