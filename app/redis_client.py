import redis
import os
import json
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

redis_client = redis.from_url(REDIS_URL, decode_responses=True)

def get_redis():
    """Get Redis client"""
    return redis_client

def cache_message(sender_id: int, receiver_id: int, message: dict, ttl: int = 3600):
    """Cache message in Redis with TTL (default 1 hour)"""
    key = f"chat:{min(sender_id, receiver_id)}:{max(sender_id, receiver_id)}"
    
    # Asegurar que el mensaje tiene el formato correcto
    cache_data = {
        "id": message.get("id"),
        "sender_id": message.get("sender_id"),
        "receiver_id": message.get("receiver_id"),
        "content": message.get("content"),
        "created_at": message.get("timestamp"),  # Mapear timestamp a created_at
        "is_read": message.get("is_read", 0)
    }
    
    redis_client.lpush(key, json.dumps(cache_data))
    redis_client.expire(key, ttl)

def get_cached_messages(user1_id: int, user2_id: int, limit: int = 50):
    """Get cached messages from Redis"""
    key = f"chat:{min(user1_id, user2_id)}:{max(user1_id, user2_id)}"
    messages = redis_client.lrange(key, 0, limit - 1)
    
    if not messages:
        return []
    
    # Convertir mensajes y asegurar formato correcto
    parsed_messages = []
    for msg in messages:
        try:
            data = json.loads(msg)
            # Asegurar que tiene created_at
            if 'timestamp' in data and 'created_at' not in data:
                data['created_at'] = data['timestamp']
            parsed_messages.append(data)
        except json.JSONDecodeError:
            continue
    
    return parsed_messages

def publish_message(channel: str, message: dict):
    """Publish message to Redis pub/sub"""
    redis_client.publish(channel, json.dumps(message))

def clear_cache(user1_id: int, user2_id: int):
    """Clear cache for a conversation"""
    key = f"chat:{min(user1_id, user2_id)}:{max(user1_id, user2_id)}"
    redis_client.delete(key)