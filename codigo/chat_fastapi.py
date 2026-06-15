# Bloco Importacao das bibliotecas usadas pelo chat em tempo real
import asyncio
import html
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

try:
    import redis.asyncio as redis
except ImportError:  # pragma: no cover - used only when dependencies are missing.
    redis = None


# Bloco Configuracao dos caminhos e da conexao com Redis
BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
CHAT_DB = INSTANCE_DIR / "chat.db"
USER_DB = INSTANCE_DIR / "usuarios.db"
CHAT_TEMPLATE = BASE_DIR / "templates" / "chat_live.html"
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Bloco Criacao da aplicacao FastAPI do chat
app = FastAPI(title="Fluir Chat em Tempo Real")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


# Bloco Criacao da tabela de historico de mensagens
def setup_database():
    INSTANCE_DIR.mkdir(exist_ok=True)
    with sqlite3.connect(CHAT_DB) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room TEXT NOT NULL,
                username TEXT NOT NULL,
                porto TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


# Bloco Salvamento de mensagem no banco SQLite
def save_message(room, username, porto, message, created_at):
    with sqlite3.connect(CHAT_DB) as conn:
        conn.execute(
            """
            INSERT INTO chat_messages (room, username, porto, message, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (room, username, porto, message, created_at),
        )


# Bloco Consulta do historico recente de uma sala
def list_messages(room, limit=50):
    with sqlite3.connect(CHAT_DB) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT username, porto, message, created_at
            FROM chat_messages
            WHERE room = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (room, limit),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


# Bloco Remocao do historico de uma sala
def delete_messages(room):
    with sqlite3.connect(CHAT_DB) as conn:
        cursor = conn.execute(
            """
            DELETE FROM chat_messages
            WHERE room = ?
            """,
            (room,),
        )
        return cursor.rowcount


# Bloco Consulta dos usuarios cadastrados para abrir chats privados
def list_chat_users(current_user, porto):
    if not USER_DB.exists():
        return []
    with sqlite3.connect(USER_DB) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT username, nome_completo, codigo_porto
            FROM users
            WHERE username != ? AND codigo_porto = ?
            ORDER BY nome_completo, username
            """,
            (current_user, porto),
        ).fetchall()
    return [dict(row) for row in rows]


# Bloco Gerenciador local de conexoes WebSocket sem Redis
class LocalConnectionManager:
    def __init__(self):
        self.rooms = {}

    async def connect(self, room, websocket):
        await websocket.accept()
        self.rooms.setdefault(room, set()).add(websocket)

    def disconnect(self, room, websocket):
        sockets = self.rooms.get(room)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self.rooms.pop(room, None)

    async def broadcast(self, room, payload):
        sockets = list(self.rooms.get(room, set()))
        for socket in sockets:
            try:
                await socket.send_json(payload)
            except RuntimeError:
                self.disconnect(room, socket)


# Bloco Estado compartilhado do chat em execucao
manager = LocalConnectionManager()
redis_client = None


# Bloco Inicializacao do banco e tentativa de conexao com Redis
@app.on_event("startup")
async def startup():
    global redis_client
    setup_database()
    if redis is None:
        return
    try:
        client = redis.from_url(REDIS_URL, decode_responses=True)
        await client.ping()
        redis_client = client
    except Exception:
        redis_client = None


# Bloco Encerramento limpo da conexao Redis
@app.on_event("shutdown")
async def shutdown():
    if redis_client is not None:
        await redis_client.aclose()


# Bloco Limpeza e limitacao de textos recebidos do usuario
def clean_text(value, fallback, limit):
    value = (value or "").strip()
    if not value:
        return fallback
    return value[:limit]


# Bloco Nome padronizado do canal Pub/Sub do Redis
def channel_name(room):
    safe_room = "".join(char for char in room if char.isalnum() or char in "-_")[:80]
    return f"fluir-chat:{safe_room or 'geral'}"


# Bloco Normalizacao do nome de sala privada entre dois usuarios
def private_room_name(first_user, second_user):
    users = sorted([clean_text(first_user, "usuario", 80), clean_text(second_user, "usuario", 80)])
    safe_users = [
        "".join(char for char in user if char.isalnum() or char in "-_")[:40] or "usuario"
        for user in users
    ]
    return f"privado-{safe_users[0]}-{safe_users[1]}"


# Bloco Redirecionamento inicial para a tela do chat
@app.get("/")
async def index():
    return RedirectResponse(url="/chat")


# Bloco Renderizacao da pagina HTML do chat
@app.get("/chat", response_class=HTMLResponse)
async def chat_page(
    user: str = Query("Funcionario"),
    porto: str = Query("BR123"),
    room: str = Query("geral"),
):
    template = CHAT_TEMPLATE.read_text(encoding="utf-8")
    replacements = {
        "{{ user }}": html.escape(clean_text(user, "Funcionario", 80)),
        "{{ porto }}": html.escape(clean_text(porto, "BR123", 20)),
        "{{ room }}": html.escape(clean_text(room, "geral", 80)),
    }
    for token, value in replacements.items():
        template = template.replace(token, value)
    return HTMLResponse(template)


# Bloco API de historico de mensagens da sala
@app.get("/history/{room}")
async def history(room: str, limit: int = Query(50, ge=1, le=100)):
    messages = await asyncio.to_thread(list_messages, clean_text(room, "geral", 80), limit)
    return {"messages": messages}


# Bloco Exclusao do historico de uma conversa
@app.delete("/history/{room}")
async def delete_history(room: str):
    deleted = await asyncio.to_thread(delete_messages, clean_text(room, "geral", 80))
    return {"deleted": deleted}


# Bloco API que lista usuarios disponiveis para chat privado
@app.get("/users")
async def users(
    user: str = Query("Funcionario"),
    porto: str = Query("BR123"),
):
    clean_user = clean_text(user, "Funcionario", 80)
    clean_porto = clean_text(porto, "BR123", 20)
    chat_users = await asyncio.to_thread(list_chat_users, clean_user, clean_porto)
    return {
        "users": [
            {
                **item,
                "private_room": private_room_name(clean_user, item["username"]),
            }
            for item in chat_users
        ]
    }


# Bloco Escuta das mensagens publicadas no Redis
async def relay_redis_messages(websocket, room):
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(channel_name(room))
    try:
        async for item in pubsub.listen():
            if item.get("type") == "message":
                await websocket.send_text(item["data"])
    finally:
        await pubsub.unsubscribe(channel_name(room))
        await pubsub.aclose()


# Bloco WebSocket principal para envio e recebimento ao vivo
@app.websocket("/ws/{room}")
async def websocket_chat(
    websocket: WebSocket,
    room: str,
    user: str = Query("Funcionario"),
    porto: str = Query("BR123"),
):
    room = clean_text(room, "geral", 80)
    user = clean_text(user, "Funcionario", 80)
    porto = clean_text(porto, "BR123", 20)
    redis_task = None

    if redis_client is None:
        await manager.connect(room, websocket)
    else:
        await websocket.accept()
        redis_task = asyncio.create_task(relay_redis_messages(websocket, room))

    try:
        while True:
            raw_message = await websocket.receive_text()
            message = clean_text(raw_message, "", 700)
            if not message:
                continue

            payload = {
                "room": room,
                "username": user,
                "porto": porto,
                "message": message,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            await asyncio.to_thread(
                save_message,
                payload["room"],
                payload["username"],
                payload["porto"],
                payload["message"],
                payload["created_at"],
            )

            if redis_client is None:
                await manager.broadcast(room, payload)
            else:
                await redis_client.publish(channel_name(room), json.dumps(payload))
    except WebSocketDisconnect:
        pass
    finally:
        if redis_task is not None:
            redis_task.cancel()
        manager.disconnect(room, websocket)
