"""
ws_manager.py - WebSocket 连接管理器
"""
from fastapi import WebSocket
from typing import List
import asyncio, json
from datetime import datetime


class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, data: dict):
        disconnected = []
        for ws in self.active:
            try:
                await ws.send_json(data)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.disconnect(ws)


seat_manager  = ConnectionManager()
alert_manager = ConnectionManager()


async def broadcast_seat_update(seat_id: int, status: str, seat_no: str):
    await seat_manager.broadcast({
        "type": "seat_update",
        "seat_id": seat_id,
        "status": status,
        "seat_no": seat_no,
        "timestamp": datetime.now().isoformat(),
    })


async def broadcast_alert(alert_id: int, seat_no: str, area_name: str):
    await alert_manager.broadcast({
        "type": "hog_alert",
        "alert_id": alert_id,
        "seat_no": seat_no,
        "area_name": area_name,
        "timestamp": datetime.now().isoformat(),
    })
