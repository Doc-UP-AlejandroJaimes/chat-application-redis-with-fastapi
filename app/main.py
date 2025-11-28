from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os

from app.database import init_db
from app.routers import auth, chat, websocket

# Create FastAPI app
app = FastAPI(
    title="Chat Application API",
    description="Simple and fast one-to-one chat application with WebSocket support",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(websocket.router)

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    init_db()
    print("✅ Database initialized")
    print("✅ Application started successfully")

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Chat Application API",
        "version": "1.0.0",
        "docs": "/docs",
        "websocket": "/ws/{user_id}"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}