"""API + WebSocket do monitor de rede com mapa."""
import asyncio
import ipaddress
import json
import logging
import sqlite3
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import db
from .poller import Poller

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

Kind = Literal["router", "switch", "radio", "olt", "server", "other"]
# Quando empacotado com PyInstaller, os arquivos ficam em sys._MEIPASS.
if getattr(sys, "frozen", False):
    STATIC = Path(sys._MEIPASS) / "app" / "static"
else:
    STATIC = Path(__file__).parent / "static"


class Hub:
    """Mantém os navegadores conectados e envia as mudanças para todos."""

    def __init__(self):
        self.clients: set[WebSocket] = set()

    async def broadcast(self, message: dict) -> None:
        data = json.dumps(message)
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_text(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


hub = Hub()


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    task = asyncio.create_task(Poller(hub.broadcast).run())
    yield
    task.cancel()


app = FastAPI(title="Monitor de rede", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _check_ip(value: str) -> str:
    # Gera ValueError se não for um IP válido; normaliza a forma (útil para IPv6).
    return str(ipaddress.ip_address(value.strip()))


class DeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    address: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    kind: Kind = "router"
    enabled: bool = True

    @field_validator("address")
    @classmethod
    def valid_ip(cls, v: str) -> str:
        return _check_ip(v)


class DevicePatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    address: Optional[str] = None
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    kind: Optional[Kind] = None
    enabled: Optional[bool] = None

    @field_validator("address")
    @classmethod
    def valid_ip(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else _check_ip(v)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/devices")
def list_devices():
    return db.list_devices()


@app.post("/api/devices", status_code=201)
async def create_device(device: DeviceIn):
    try:
        new_id = db.create_device(device.model_dump())
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Já existe um dispositivo com esse IP")
    created = db.get_device(new_id)
    await hub.broadcast({"type": "device", "device": created})
    return created


@app.patch("/api/devices/{device_id}")
async def update_device(device_id: int, patch: DevicePatch):
    fields = {k: v for k, v in patch.model_dump(exclude_unset=True).items() if v is not None}
    try:
        found = db.update_device(device_id, fields)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Já existe um dispositivo com esse IP")
    if not found:
        raise HTTPException(404, "Dispositivo não encontrado")
    updated = db.get_device(device_id)
    await hub.broadcast({"type": "device", "device": updated})
    return updated


@app.delete("/api/devices/{device_id}", status_code=204)
async def delete_device(device_id: int):
    if not db.delete_device(device_id):
        raise HTTPException(404, "Dispositivo não encontrado")
    await hub.broadcast({"type": "deleted", "id": device_id})


@app.get("/api/devices/{device_id}/history")
def device_history(device_id: int, hours: float = 24):
    if db.get_device(device_id) is None:
        raise HTTPException(404, "Dispositivo não encontrado")
    hours = min(max(hours, 0.1), 24 * 7)
    return db.history(device_id, time.time() - hours * 3600)


@app.websocket("/ws")
async def websocket(ws: WebSocket):
    await ws.accept()
    hub.clients.add(ws)
    try:
        await ws.send_text(json.dumps({"type": "snapshot", "devices": db.list_devices()}))
        while True:
            await ws.receive_text()  # mantém a conexão; o cliente não envia comandos
    except WebSocketDisconnect:
        pass
    finally:
        hub.clients.discard(ws)
