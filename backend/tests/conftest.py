import os

# 单元测试不依赖数据库，也不要在 TestClient 启动时创建管理员
os.environ.setdefault("APP_ENV", "test")
os.environ["ADMIN_INIT_PASSWORD"] = ""
