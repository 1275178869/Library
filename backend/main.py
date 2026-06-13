"""
main.py - FastAPI 主程序入口
"""
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from database import init_db
from routers import auth_router, venue_router, seat_router, res_router, \
                    user_router, vio_router, alert_router, stats_router
from simulator import start_scheduler
from ws_manager import seat_manager, alert_manager

app = FastAPI(
    title="图书馆座位智能识别系统",
    description="基于深度学习的图书馆座位占座智能识别与管理平台",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Mount static frontend ────────────────────────────────────────────────────
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=os.path.join(FRONTEND_DIR, "static")), name="static")

# ─── API Routers ──────────────────────────────────────────────────────────────
for router in [auth_router, venue_router, seat_router, res_router,
               user_router, vio_router, alert_router, stats_router]:
    app.include_router(router)

# ─── WebSocket Endpoints ──────────────────────────────────────────────────────
@app.websocket("/ws/seats")
async def ws_seats(websocket: WebSocket):
    await seat_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()  # keep alive
    except WebSocketDisconnect:
        seat_manager.disconnect(websocket)

@app.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket):
    await alert_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        alert_manager.disconnect(websocket)

# ─── Frontend Routes ──────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
def student_index():
    path = os.path.join(FRONTEND_DIR, "student", "index.html")
    return FileResponse(path)

@app.get("/admin", include_in_schema=False)
def admin_index():
    path = os.path.join(FRONTEND_DIR, "admin", "index.html")
    return FileResponse(path)

@app.get("/admin/{full_path:path}", include_in_schema=False)
def admin_catch(full_path: str):
    path = os.path.join(FRONTEND_DIR, "admin", "index.html")
    return FileResponse(path)

# ─── Lifecycle ────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    init_db()
    start_scheduler()
    print("🚀 Library Seat System started at http://localhost:8000")
    print("   Student: http://localhost:8000/")
    print("   Admin:   http://localhost:8000/admin")
    print("   API Docs:http://localhost:8000/docs")

@app.on_event("shutdown")
async def shutdown():
    from simulator import scheduler
    if scheduler.running:
        scheduler.shutdown()
