from datetime import datetime

from pydantic import BaseModel, Field


# ========== 数据源 ==========

class DatasourceCreate(BaseModel):
    name: str = Field(..., max_length=100, description="数据源显示名称")
    host: str = Field(..., max_length=255)
    port: int = Field(default=3306)
    username: str = Field(..., max_length=100)
    password: str = Field(..., max_length=255)
    database_name: str = Field(..., max_length=100)
    description: str | None = None


class DatasourceUpdate(BaseModel):
    name: str | None = None
    host: str | None = None
    port: int | None = None
    username: str | None = None
    password: str | None = None
    database_name: str | None = None
    description: str | None = None


class DatasourceOut(BaseModel):
    id: str
    name: str
    host: str
    port: int
    username: str
    database_name: str
    description: str | None
    is_active: bool
    is_demo: bool
    status: str
    schema_synced_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ========== 会话 ==========

class ConversationCreate(BaseModel):
    title: str = "新对话"


class ConversationUpdate(BaseModel):
    title: str


class ConversationOut(BaseModel):
    id: str
    title: str
    datasource_id: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ========== 消息 ==========

class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    sql_query: str | None
    query_result: dict | None
    chart_config: dict | None
    datasource_id: str | None
    token_usage: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ========== 查询 ==========

class ChatRequest(BaseModel):
    conversation_id: str
    question: str
    llm_provider: str | None = None  # "deepseek" | "qwen" | "openai" | None=使用后端默认值
