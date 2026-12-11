"""User-facing chat + conversation history."""

import time
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_session
from app.core.deps import get_current_user
from app.models import Conversation, Message, MessageRole, User
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationOut,
    MessageOut,
)
from app.services.rag import RAGServiceError, answer_question

router = APIRouter(tags=["chat"])


async def _get_owned_conversation(
    session: AsyncSession, conversation_id: uuid.UUID, user: User
) -> Conversation:
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Suhbat topilmadi.",
        )
    return conversation


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    started = time.perf_counter()
    question = payload.question.strip()
    if len(question) < 2:
        raise HTTPException(status_code=422, detail="Savol juda qisqa.")

    if payload.conversation_id:
        conversation = await _get_owned_conversation(session, payload.conversation_id, user)
    else:
        conversation = Conversation(user_id=user.id, title=question[:80])
        session.add(conversation)
        await session.flush()

    history_rows = (
        await session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.desc())
            .limit(settings.history_messages)
        )
    ).all()
    history = [(message.role, message.content) for message in reversed(history_rows)]

    user_message = Message(
        conversation_id=conversation.id, role=MessageRole.USER, content=question
    )
    session.add(user_message)
    await session.flush()

    try:
        result = await answer_question(session, question, history)
    except RAGServiceError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI xizmati vaqtincha ishlamayapti. {exc}",
        ) from exc

    assistant_message = Message(
        conversation_id=conversation.id,
        role=MessageRole.ASSISTANT,
        content=result.answer,
        sources=result.sources or None,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
    session.add(assistant_message)
    conversation.updated_at = datetime.now(UTC)
    if conversation.title == "Yangi suhbat":
        conversation.title = question[:80]
    await session.commit()
    await session.refresh(assistant_message)

    return ChatResponse(
        conversation_id=conversation.id,
        message=MessageOut.model_validate(assistant_message),
        latency_ms=assistant_message.latency_ms or 0,
    )


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    rows = await session.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(200)
    )
    return list(rows)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    conversation = await session.scalar(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.user_id == user.id)
        .options(selectinload(Conversation.messages))
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Suhbat topilmadi.")
    return conversation


@router.delete(
    "/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    conversation = await _get_owned_conversation(session, conversation_id, user)
    await session.delete(conversation)
    await session.commit()
