"""FastAPI 入口：仅挂载 API 路由（前端已拆分为 React+Vite，见 user/ 与 admin/）。

启动后端：
    .venv/Scripts/python.exe src/main.py
    # 或
    .venv/Scripts/python.exe -m uvicorn main:app --app-dir src --reload

启动前端（另开终端）：
    cd user && npm run dev    # 用户页 http://localhost:5173
    cd admin && npm run dev   # 审批页 http://localhost:5174
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import router


app = FastAPI(title="退款审批 HITL", version="0.1.0")

# 前端跑在独立端口，放开跨域（Vite proxy 已规避，这里兜底直连 API 的场景）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
