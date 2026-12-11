from fastapi import APIRouter

from app.api.routes import admin, admin_documents, auth, chat, library

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(library.router)
api_router.include_router(admin_documents.router)
api_router.include_router(admin.router)

__all__ = ["api_router"]
