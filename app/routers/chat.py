from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc, func
from typing import List

from app.database import get_db
from app.models import User, Message
from app.schemas import MessageResponse, ConversationResponse
from app.redis_client import get_cached_messages, clear_cache

router = APIRouter(prefix="/chat", tags=["Chat"])

@router.get("/messages/{other_user_id}", response_model=List[MessageResponse])
def get_messages(
    current_user_id: int,
    other_user_id: int,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db)
):
    """
    Get message history between current user and another user
    Messages are ordered by created_at DESC (newest first)
    """
    # Verify both users exist
    user1 = db.query(User).filter(User.id == current_user_id).first()
    user2 = db.query(User).filter(User.id == other_user_id).first()
    
    if not user1 or not user2:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Si hay offset, no usar caché (significa paginación)
    if offset == 0:
        # Intentar obtener del caché
        try:
            cached = get_cached_messages(current_user_id, other_user_id, limit)
            if cached and len(cached) > 0:
                print(f"✅ Usando {len(cached)} mensajes desde Redis caché")
                return cached
        except Exception as e:
            print(f"⚠️ Error al obtener caché de Redis: {e}")
            # Si hay error con el caché, limpiar y continuar con la BD
            clear_cache(current_user_id, other_user_id)
    
    print(f"📊 Obteniendo mensajes desde PostgreSQL")
    # Get messages from database
    messages = db.query(Message).filter(
        or_(
            and_(Message.sender_id == current_user_id, Message.receiver_id == other_user_id),
            and_(Message.sender_id == other_user_id, Message.receiver_id == current_user_id)
        )
    ).order_by(desc(Message.created_at)).offset(offset).limit(limit).all()
    
    # Mark messages as read
    db.query(Message).filter(
        and_(
            Message.sender_id == other_user_id,
            Message.receiver_id == current_user_id,
            Message.is_read == 0
        )
    ).update({"is_read": 1})
    db.commit()
    
    return messages

@router.get("/conversations/{user_id}", response_model=List[ConversationResponse])
def get_conversations(user_id: int, db: Session = Depends(get_db)):
    """
    Get all conversations for a user with last message and unread count
    """
    # Verify user exists
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Subquery to get last message for each conversation
    subquery = db.query(
        func.max(Message.id).label('max_id')
    ).filter(
        or_(Message.sender_id == user_id, Message.receiver_id == user_id)
    ).group_by(
        func.case(
            (Message.sender_id == user_id, Message.receiver_id),
            else_=Message.sender_id
        )
    ).subquery()
    
    # Get last messages
    last_messages = db.query(Message).filter(
        Message.id.in_(subquery)
    ).all()
    
    conversations = []
    for msg in last_messages:
        other_user_id = msg.receiver_id if msg.sender_id == user_id else msg.sender_id
        other_user = db.query(User).filter(User.id == other_user_id).first()
        
        # Count unread messages
        unread_count = db.query(Message).filter(
            and_(
                Message.sender_id == other_user_id,
                Message.receiver_id == user_id,
                Message.is_read == 0
            )
        ).count()
        
        conversations.append(ConversationResponse(
            user_id=other_user.id,
            username=other_user.username,
            last_message=msg.content,
            last_message_time=msg.created_at,
            unread_count=unread_count
        ))
    
    # Sort by last message time
    conversations.sort(key=lambda x: x.last_message_time, reverse=True)
    
    return conversations

@router.delete("/cache/{user1_id}/{user2_id}")
def clear_conversation_cache(user1_id: int, user2_id: int):
    """Clear cache for a specific conversation (for testing)"""
    clear_cache(user1_id, user2_id)
    return {"message": f"Cache cleared for conversation between user {user1_id} and {user2_id}"}