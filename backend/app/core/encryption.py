"""AES 加密/解密工具 — 用于数据源密码的安全存储。

使用 cryptography 库的 Fernet 对称加密（AES-128-CBC + HMAC-SHA256）。
密钥通过 .env 中的 DATASOURCE_ENCRYPT_KEY 配置（URL-safe base64 编码的 32 字节）。

密钥生成方式（首次部署时运行）：
    from cryptography.fernet import Fernet
    print(Fernet.generate_key().decode())
"""
import logging
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_fernet() -> Fernet:
    """获取 Fernet 实例（单例，避免重复解析密钥）。"""
    key = settings.DATASOURCE_ENCRYPT_KEY
    if not key or key == "your_32_byte_base64_key_here":
        # 开发环境：自动生成临时密钥（重启后密钥变化，已加密密码将无法解密）
        generated = Fernet.generate_key()
        logger.warning(
            "DATASOURCE_ENCRYPT_KEY 未配置，已生成临时密钥（重启后失效）。"
            "生产环境请在 .env 中配置固定密钥：%s",
            generated.decode(),
        )
        return Fernet(generated)
    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except Exception as e:
        raise ValueError(
            f"DATASOURCE_ENCRYPT_KEY 格式无效（需为 URL-safe base64 编码的 32 字节）: {e}"
        ) from e


def encrypt_password(plain_text: str) -> str:
    """加密明文密码，返回 base64 编码的密文字符串。"""
    return _get_fernet().encrypt(plain_text.encode("utf-8")).decode("utf-8")


def decrypt_password(cipher_text: str) -> str:
    """解密密文，返回明文密码。

    Raises:
        InvalidToken: 密文无效或密钥不匹配
    """
    try:
        return _get_fernet().decrypt(cipher_text.encode("utf-8")).decode("utf-8")
    except InvalidToken as e:
        raise ValueError("数据源密码解密失败，密钥可能已变更") from e
