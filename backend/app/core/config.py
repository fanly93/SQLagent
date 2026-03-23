from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 系统 MySQL
    SYS_MYSQL_HOST: str = "localhost"
    SYS_MYSQL_PORT: int = 3306
    SYS_MYSQL_USER: str = "root"
    SYS_MYSQL_PASSWORD: str = ""
    SYS_MYSQL_DATABASE: str = "sql_agent_sys"

    @property
    def sys_mysql_dsn(self) -> str:
        return (
            f"mysql+aiomysql://{self.SYS_MYSQL_USER}:{self.SYS_MYSQL_PASSWORD}"
            f"@{self.SYS_MYSQL_HOST}:{self.SYS_MYSQL_PORT}/{self.SYS_MYSQL_DATABASE}"
            "?charset=utf8mb4"
        )

    @property
    def sys_mysql_dsn_sync(self) -> str:
        """同步驱动（pymysql），用于 Schema 提取等同步场景"""
        return (
            f"mysql+pymysql://{self.SYS_MYSQL_USER}:{self.SYS_MYSQL_PASSWORD}"
            f"@{self.SYS_MYSQL_HOST}:{self.SYS_MYSQL_PORT}/{self.SYS_MYSQL_DATABASE}"
            "?charset=utf8mb4"
        )

    # LLM 配置
    DEFAULT_LLM_PROVIDER: str = "deepseek"

    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    DASHSCOPE_API_KEY: str = ""
    DASHSCOPE_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    QWEN_MODEL: str = "qwen3.5-plus"

    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"

    # 数据源密码加密密钥（Fernet 要求 URL-safe base64 编码的 32 字节）
    DATASOURCE_ENCRYPT_KEY: str = ""

    # Embedding
    EMBEDDING_MODEL: str = "text-embedding-v4"

    # FAISS 索引存储根目录（相对于 backend/ 运行目录）
    FAISS_INDEX_DIR: str = "data/faiss"


settings = Settings()
