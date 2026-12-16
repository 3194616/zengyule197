import os
from unittest.mock import patch

# 测试强制使用内存数据库，绝不连接开发中的 MySQL。
with patch.dict(os.environ, {
    "DATABASE_URL": "sqlite+pysqlite:///:memory:",
    "COOKIE_SECURE": "false",
    "COOKIE_SAMESITE": "lax",
    "TRUSTED_ORIGINS": "http://127.0.0.1:5173",
}):
    from backend import main

if main.engine.url.database != ":memory:" or main.engine.dialect.name != "sqlite":
    raise RuntimeError("停止测试：需要独立的 SQLite 内存数据库。")
