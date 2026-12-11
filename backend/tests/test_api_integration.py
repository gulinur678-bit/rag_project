import uuid

import pytest

from tests.conftest import login

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_login_and_role_authorization(make_client, admin_user):
    async with make_client() as client:
        bad = await client.post(
            "/api/auth/login",
            json={"email": "admin@test.uz", "password": "wrong"},
        )
        assert bad.status_code == 401

        headers = await login(client, "admin@test.uz", "Admin123!")
        me = await client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["role"] == "admin"

        created = await client.post(
            "/api/admin/users",
            headers=headers,
            json={
                "email": "Employee@Test.uz",
                "full_name": "Test Employee",
                "password": "Employee123!",
                "role": "user",
            },
        )
        assert created.status_code == 201
        assert created.json()["email"] == "employee@test.uz"

        duplicate = await client.post(
            "/api/admin/users",
            headers=headers,
            json={
                "email": "employee@test.uz",
                "full_name": "Duplicate",
                "password": "Employee123!",
                "role": "user",
            },
        )
        assert duplicate.status_code == 409

        user_headers = await login(client, "employee@test.uz", "Employee123!")
        assert (await client.get("/api/auth/me", headers=user_headers)).status_code == 200
        assert (await client.get("/api/conversations", headers=user_headers)).status_code == 200
        forbidden = await client.get("/api/admin/stats", headers=user_headers)
        assert forbidden.status_code == 403
        assert (await client.get("/api/admin/stats", headers=headers)).status_code == 200


@pytest.mark.asyncio
async def test_admin_cannot_delete_or_block_self(make_client, admin_user):
    async with make_client() as client:
        headers = await login(client, "admin@test.uz", "Admin123!")
        delete = await client.delete(f"/api/admin/users/{admin_user.id}", headers=headers)
        assert delete.status_code == 400

        patch = await client.patch(
            f"/api/admin/users/{admin_user.id}",
            headers=headers,
            json={"is_active": False},
        )
        assert patch.status_code == 400


@pytest.mark.asyncio
async def test_chat_persists_history_and_is_private(make_client, session_factory, admin_user):
    from app.api.routes import chat as chat_routes
    from app.core.security import hash_password
    from app.models import User, UserRole
    from app.services.rag import RAGAnswer

    async with session_factory() as session:
        other = User(
            email="other@test.uz",
            full_name="Other User",
            hashed_password=hash_password("Other123!"),
            role=UserRole.USER,
        )
        session.add(other)
        await session.commit()

    async def fake_answer(_session, _question, _history):
        return RAGAnswer(
            answer="Yillik ta'til 24 ish kuni [1].",
            sources=[
                {
                    "ref": 1,
                    "document_id": str(uuid.uuid4()),
                    "document_title": "Ta'til siyosati",
                    "filename": "tatil.pdf",
                    "page": 3,
                    "snippet": "Yillik haq to'lanadigan ta'til 24 ish kunini tashkil qiladi.",
                    "score": 0.88,
                }
            ],
            retrieved_count=1,
        )

    original = chat_routes.answer_question
    chat_routes.answer_question = fake_answer
    try:
        async with make_client() as client:
            headers = await login(client, "admin@test.uz", "Admin123!")
            response = await client.post(
                "/api/chat", headers=headers, json={"question": "Ta'til necha kun?"}
            )
            assert response.status_code == 200, response.text
            payload = response.json()
            conversation_id = payload["conversation_id"]
            assert payload["message"]["content"].endswith("[1].")
            assert payload["message"]["sources"][0]["page"] == 3

            listing = await client.get("/api/conversations", headers=headers)
            assert len(listing.json()) == 1
            assert listing.json()[0]["title"].startswith("Ta'til")

            detail = await client.get(
                f"/api/conversations/{conversation_id}", headers=headers
            )
            assert [m["role"] for m in detail.json()["messages"]] == ["user", "assistant"]

            other_headers = await login(client, "other@test.uz", "Other123!")
            hidden = await client.get(
                f"/api/conversations/{conversation_id}", headers=other_headers
            )
            assert hidden.status_code == 404
            denied = await client.delete(
                f"/api/conversations/{conversation_id}", headers=other_headers
            )
            assert denied.status_code == 404
    finally:
        chat_routes.answer_question = original


@pytest.mark.asyncio
async def test_document_upload_validation_and_duplicate_protection(
    make_client, admin_user, monkeypatch
):
    from app.api.routes import admin_documents

    async def noop(_document_id):
        return None

    monkeypatch.setattr(admin_documents, "process_document", noop)

    async with make_client() as client:
        headers = await login(client, "admin@test.uz", "Admin123!")

        not_pdf = await client.post(
            "/api/admin/documents",
            headers=headers,
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert not_pdf.status_code == 400

        pdf_bytes = b"%PDF-1.4\n% test document\n"
        upload = await client.post(
            "/api/admin/documents",
            headers=headers,
            files={"file": ("Siyosat_2026.pdf", pdf_bytes, "application/pdf")},
        )
        assert upload.status_code == 202, upload.text
        document = upload.json()
        assert document["title"] == "Siyosat 2026"
        assert document["status"] == "pending"

        duplicate = await client.post(
            "/api/admin/documents",
            headers=headers,
            files={"file": ("copy.pdf", pdf_bytes, "application/pdf")},
        )
        assert duplicate.status_code == 409

        listed = await client.get("/api/admin/documents", headers=headers)
        assert len(listed.json()) == 1

        employee_headers = await _create_employee(client, headers)
        forbidden = await client.get("/api/admin/documents", headers=employee_headers)
        assert forbidden.status_code == 403

        deleted = await client.delete(
            f"/api/admin/documents/{document['id']}", headers=headers
        )
        assert deleted.status_code == 204
        assert (await client.get("/api/admin/documents", headers=headers)).json() == []


async def _create_employee(client, admin_headers):
    await client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": "doc-reader@test.uz",
            "full_name": "Doc Reader",
            "password": "Reader123!",
            "role": "user",
        },
    )
    return await login(client, "doc-reader@test.uz", "Reader123!")
