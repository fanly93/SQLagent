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

    # LLM 配置
    DEFAULT_LLM_PROVIDER: str = "deepseek"

    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    DASHSCOPE_API_KEY: str = ""
    QWEN_MODEL: str = "qwen-max"

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"

    # 数据源密码加密密钥（Fernet 要求 32 字节 base64 编码）
    DATASOURCE_ENCRYPT_KEY: str = ""

    # Embedding
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"


settings = Settings()
