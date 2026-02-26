from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.orm import Session
from typing import Dict
from datetime import datetime
import json

from app.database import get_db, SessionLocal
from app.models import Message, User
from app.redis_client import cache_message, publish_message

router = APIRouter(tags=["WebSocket"])

# Store active WebSocket connections
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, WebSocket] = {}
    
    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        print(f"User {user_id} connected. Total connections: {len(self.active_connections)}")
    
    def disconnect(self, user_id: int):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            print(f"User {user_id} disconnected. Total connections: {len(self.active_connections)}")
    
    async def send_personal_message(self, message: dict, user_id: int):
        if user_id in self.active_connections:
            websocket = self.active_connections[user_id]
            await websocket.send_json(message)
    
    async def broadcast(self, message: dict):
        for connection in self.active_connections.values():
            await connection.send_json(message)

manager = ConnectionManager()

@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: int):
    """
    WebSocket endpoint for real-time chat
    Client sends: {"receiver_id": int, "content": str}
    Client receives: {"sender_id": int, "receiver_id": int, "content": str, "timestamp": str}
    """
    await manager.connect(user_id, websocket)
    db = SessionLocal()
    
    try:
        # Verify user exists
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            await websocket.close(code=4004, reason="User not found")
            return
        
        # Send connection confirmation
        await websocket.send_json({
            "type": "connection",
            "message": f"Connected as user {user_id}",
            "user_id": user_id,
            "username": user.username
        })
        
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            
            receiver_id = data.get("receiver_id")
            content = data.get("content")
            
            if not receiver_id or not content:
                await websocket.send_json({
                    "type": "error",
                    "message": "receiver_id and content are required"
                })
                continue
            
            # Verify receiver exists
            receiver = db.query(User).filter(User.id == receiver_id).first()
            if not receiver:
                await websocket.send_json({
                    "type": "error",
                    "message": "Receiver not found"
                })
                continue
            
            # Save message to database
            new_message = Message(
                sender_id=user_id,
                receiver_id=receiver_id,
                content=content
            )
            db.add(new_message)
            db.commit()
            db.refresh(new_message)
            
            # Prepare message data
            message_data = {
                "type": "message",
                "id": new_message.id,
                "sender_id": user_id,
                "receiver_id": receiver_id,
                "content": content,
                "timestamp": new_message.created_at.isoformat(),
                "created_at": new_message.created_at.isoformat(),  # Añadir created_at también
                "is_read": 0
            }
            
            # Cache message in Redis
            cache_message(user_id, receiver_id, message_data)
            
            # Send to receiver if online
            await manager.send_personal_message(message_data, receiver_id)
            
            # Send confirmation to sender
            await manager.send_personal_message({
                **message_data,
                "type": "sent_confirmation"
            }, user_id)
            
    except WebSocketDisconnect:
        manager.disconnect(user_id)
        print(f"User {user_id} disconnected")
    except Exception as e:
        print(f"Error in WebSocket for user {user_id}: {str(e)}")
        manager.disconnect(user_id)
    finally:
        db.close()

@router.get("/ws/active-users")
async def get_active_users():
    """Get list of currently connected users"""
    return {
        "active_users": list(manager.active_connections.keys()),
        "count": len(manager.active_connections)
    }