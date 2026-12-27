
from app.db.database import SessionLocal

from app.core.security import hash_password, verify_password

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)

from app.crud.role import (
    get_role_by_id,
    get_role_by_name,
    get_all_roles,
)

from app.crud.user import (
    create_user,
    get_user_by_id,
    get_user_by_email,
    get_all_users,
    get_users_by_role,
    update_user,
    deactivate_user,
    activate_user,
    delete_user,
)

from app.crud.subject import (
    create_subject,
    get_subject_by_id,
    get_subject_by_name,
    get_subject_by_code,
    get_all_subjects,
    get_active_subjects,
    update_subject,
    delete_subject,
)

import uuid

from app.crud.document import (
    create_document,
    get_document_by_id,
    get_document_by_checksum,
    get_all_documents,
    get_documents_by_subject,
    get_documents_by_status,
    update_document,
    delete_document,
)

from app.crud.document_version import (
    create_document_version,
    get_document_version_by_id,
    get_versions_by_document,
    get_active_version,
    update_document_version,
    delete_document_version,
)

from app.crud.document_chunk import (
    create_document_chunk,
    get_document_chunk_by_id,
    get_chunks_by_document,
    get_chunks_by_version,
    update_document_chunk,
    delete_document_chunk,
)

from app.crud.document_asset import (
    create_document_asset,
    get_document_asset_by_id,
    get_assets_by_document,
    get_assets_by_version,
    delete_document_asset,
)

from app.crud.extracted_table import (
    create_extracted_table,
    get_extracted_table_by_id,
    get_tables_by_document,
    get_tables_by_version,
    delete_extracted_table,
)

from app.crud.ingestion_job import (
    create_ingestion_job,
    get_ingestion_job_by_id,
    get_jobs_by_document,
    get_jobs_by_status,
    update_ingestion_job,
    delete_ingestion_job,
)

from app.crud.conversation import (
    create_conversation,
    get_conversation_by_id,
    get_conversations_by_user,
    get_active_conversations_by_user,
    update_conversation,
    delete_conversation,
)

from app.crud.message import (
    create_message,
    get_message_by_id,
    get_messages_by_conversation,
    delete_message,
)

ADMIN_ROLE_ID = "89f85f7f-e2fc-495d-be16-d0de05d824be"
STUDENT_ROLE_ID = "974f000f-971f-49bb-8c64-827c8c552c3e"


def check(name, condition):
    if not condition:
        raise AssertionError(f"FAILED: {name}")

    print(f"PASSED: {name}")

def test_password_security():
    print("\n========== PASSWORD SECURITY TESTS ==========")

    password = "TestPassword@123"

    # Test password hashing
    hashed_password = hash_password(password)

    check(
        "Password hashing",
        hashed_password != password,
    )

    # Test that the hash is not plain text
    check(
        "Password hash format",
        hashed_password.startswith("$2"),
    )

    # Test correct password
    check(
        "Correct password verification",
        verify_password(password, hashed_password),
    )

    # Test incorrect password
    check(
        "Incorrect password rejection",
        not verify_password("WrongPassword@123", hashed_password),
    )

    # Test empty password
    check(
        "Empty password rejection",
        not verify_password("", hashed_password),
    )

    # Test that separate hashes differ
    second_hash = hash_password(password)

    check(
        "Unique hash generation",
        hashed_password != second_hash,
    )

def test_jwt_security():
    print("\n========== JWT SECURITY TESTS ==========")

    payload = {
        "sub": "admin@example.com",
        "role": "admin",
    }

    token = create_access_token(payload)

    check(
        "JWT token generation",
        isinstance(token, str) and len(token) > 0,
    )

    decoded = decode_access_token(token)

    check(
        "JWT token decoding",
        decoded is not None,
    )

    check(
        "JWT subject validation",
        decoded["sub"] == "admin@example.com",
    )

    check(
        "JWT role validation",
        decoded["role"] == "admin",
    )

    check(
        "JWT expiration claim",
        "exp" in decoded,
    )

    check(
        "Invalid JWT rejection",
        decode_access_token("invalid.token.value") is None,
    )

def test_authentication(db):
    from app.services.auth_service import authenticate_user

    print("\n========== AUTHENTICATION TESTS ==========")

    admin = authenticate_user(
        db,
        "admin@example.com",
        "admin@123"
    )
    check("Admin login with correct credentials", admin is not None)
    check("Admin role validation", admin.role.name == "admin")

    student = authenticate_user(
        db,
        "student@example.com",
        "student@123"
    )
    check("Student login with correct credentials", student is not None)
    check("Student role validation", student.role.name == "student")

    check(
        "Reject incorrect password",
        authenticate_user(db, "admin@example.com", "wrong") is None
    )

    check(
        "Reject unknown email",
        authenticate_user(db, "unknown@example.com", "password") is None
    )

def test_role_crud(db):
    print("\n========== ROLE TESTS ==========")

    admin = get_role_by_id(db, ADMIN_ROLE_ID)
    check("Get role by ID", admin is not None and admin.name == "admin")

    student = get_role_by_name(db, "student")
    check("Get role by name", student is not None)

    roles = get_all_roles(db)
    check("Get all roles", len(roles) >= 2)


def test_user_crud(db):
    print("\n========== USER TESTS ==========")

    email = "combined.crud.student@example.com"

    # Remove an old test record if a previous run was interrupted.
    old_user = get_user_by_email(db, email)

    if old_user:
        delete_user(db, old_user.id)

    user = create_user(db, {
        "full_name": "Combined CRUD Student",
        "email": email,
        "password_hash": "test_hashed_password",
        "role_id": STUDENT_ROLE_ID,
    })

    check("Create user", user is not None)

    fetched = get_user_by_id(db, user.id)
    check("Get user by ID", fetched is not None)

    fetched = get_user_by_email(db, email)
    check("Get user by email", fetched is not None)

    users = get_all_users(db)
    check("Get all users", len(users) >= 1)

    role_users = get_users_by_role(db, STUDENT_ROLE_ID)
    check("Get users by role", any(u.id == user.id for u in role_users))

    updated = update_user(
        db, user.id, {"full_name": "Updated Combined Student"}
    )
    check("Update user", updated.full_name == "Updated Combined Student")

    deactivated = deactivate_user(db, user.id)
    check("Deactivate user", deactivated.is_active is False)

    activated = activate_user(db, user.id)
    check("Activate user", activated.is_active is True)

    deleted = delete_user(db, user.id)
    check("Delete user", deleted is not None)


def test_subject_crud(db):
    print("\n========== SUBJECT TESTS ==========")

    name = "Combined CRUD Test Mathematics"
    code = "COMBINED-MATH"

    # Remove an old test subject if a previous run was interrupted.
    old_subject = get_subject_by_code(db, code)

    if old_subject:
        delete_subject(db, old_subject.id)

    subject = create_subject(db, {
        "name": name,
        "code": code,
        "description": "Temporary subject for CRUD testing",
        "is_active": True,
    })

    check("Create subject", subject is not None)

    fetched = get_subject_by_id(db, subject.id)
    check("Get subject by ID", fetched is not None)

    fetched = get_subject_by_name(db, name)
    check("Get subject by name", fetched is not None)

    fetched = get_subject_by_code(db, code)
    check("Get subject by code", fetched is not None)

    subjects = get_all_subjects(db)
    check("Get all subjects", len(subjects) >= 1)

    active_subjects = get_active_subjects(db)
    check(
        "Get active subjects",
        any(s.id == subject.id for s in active_subjects)
    )

    updated = update_subject(
        db,
        subject.id,
        {"description": "Updated test description"}
    )
    check(
        "Update subject",
        updated.description == "Updated test description"
    )

    deleted = delete_subject(db, subject.id)
    check("Delete subject", deleted is not None)


def test_remaining_crud(db):
    print("\n========== DOCUMENT AND RELATED TESTS ==========")

    email = "combined.document.test@example.com"
    subject_code = "COMBINED-DOC-TEST"

    user = None
    subject = None
    document = None
    conversation = None

    try:
        # --------------------------------
        # CREATE TEMPORARY USER
        # --------------------------------

        user = create_user(db, {
            "full_name": "Document CRUD Test User",
            "email": email,
            "password_hash": "test_hashed_password",
            "role_id": STUDENT_ROLE_ID,
        })

        check("Create temporary document user", user is not None)

        # --------------------------------
        # CREATE TEMPORARY SUBJECT
        # --------------------------------

        subject = create_subject(db, {
            "name": "Combined Document Test Subject",
            "code": subject_code,
            "description": "Temporary document test subject",
            "is_active": True,
        })

        check("Create temporary document subject", subject is not None)

        # --------------------------------
        # DOCUMENT TESTS
        # --------------------------------

        print("\n--- DOCUMENT ---")

        checksum = uuid.uuid4().hex * 2

        document = create_document(db, {
            "title": "Combined CRUD Test PDF",
            "description": "Temporary document for CRUD testing",
            "subject_id": subject.id,
            "uploaded_by": user.id,
            "file_path": "storage/test/combined_crud_test.pdf",
            "file_name": "combined_crud_test.pdf",
            "file_type": "pdf",
            "file_size": 1024,
            "checksum": checksum,
            "status": "pending",
            "total_pages": 5,
        })

        check("Create document", document is not None)

        fetched = get_document_by_id(db, document.id)
        check("Get document by ID", fetched is not None)

        fetched = get_document_by_checksum(db, checksum)
        check("Get document by checksum", fetched is not None)

        documents = get_all_documents(db)
        check("Get all documents", any(d.id == document.id for d in documents))

        documents = get_documents_by_subject(db, subject.id)
        check("Get documents by subject", any(d.id == document.id for d in documents))

        documents = get_documents_by_status(db, "pending")
        check("Get documents by status", any(d.id == document.id for d in documents))

        updated = update_document(
            db,
            document.id,
            {"title": "Updated Combined CRUD PDF"}
        )
        check("Update document", updated.title == "Updated Combined CRUD PDF")

        # --------------------------------
        # DOCUMENT VERSION TESTS
        # --------------------------------

        print("\n--- DOCUMENT VERSION ---")

        version = create_document_version(db, {
            "document_id": document.id,
            "version_number": 1,
            "file_path": "storage/test/combined_crud_test_v1.pdf",
            "checksum": uuid.uuid4().hex * 2,
            "file_size": 1024,
            "total_pages": 5,
            "is_active": True,
        })

        check("Create document version", version is not None)

        fetched = get_document_version_by_id(db, version.id)
        check("Get document version by ID", fetched is not None)

        versions = get_versions_by_document(db, document.id)
        check("Get versions by document", any(v.id == version.id for v in versions))

        active_version = get_active_version(db, document.id)
        check("Get active version", active_version is not None)

        updated = update_document_version(
            db,
            version.id,
            {"total_pages": 6}
        )
        check("Update document version", updated.total_pages == 6)

        # --------------------------------
        # DOCUMENT CHUNK TESTS
        # --------------------------------

        print("\n--- DOCUMENT CHUNK ---")

        chunk = create_document_chunk(db, {
            "document_id": document.id,
            "version_id": version.id,
            "chunk_index": 0,
            "chunk_text": "This is a temporary test chunk.",
            "token_count": 8,
            "page_number": 1,
            "chapter_title": "Test Chapter",
            "section_title": "Test Section",
            "section_path": "Test Chapter > Test Section",
            "source_order": 1,
            "source_start_offset": 0,
            "source_end_offset": 32,
            "qdrant_point_id": uuid.uuid4(),
        })

        check("Create document chunk", chunk is not None)

        fetched = get_document_chunk_by_id(db, chunk.id)
        check("Get document chunk by ID", fetched is not None)

        chunks = get_chunks_by_document(db, document.id)
        check("Get chunks by document", any(c.id == chunk.id for c in chunks))

        chunks = get_chunks_by_version(db, version.id)
        check("Get chunks by version", any(c.id == chunk.id for c in chunks))

        updated = update_document_chunk(
            db,
            chunk.id,
            {"section_title": "Updated Test Section"}
        )
        check("Update document chunk", updated.section_title == "Updated Test Section")

        deleted = delete_document_chunk(db, chunk.id)
        check("Delete document chunk", deleted is not None)

        # --------------------------------
        # DOCUMENT ASSET TESTS
        # --------------------------------

        print("\n--- DOCUMENT ASSET ---")

        asset = create_document_asset(db, {
            "document_id": document.id,
            "version_id": version.id,
            "asset_type": "image",
            "file_path": "storage/test/test_image.png",
            "file_name": "test_image.png",
            "page_number": 1,
            "caption": "Test image",
            "description": "Temporary image asset",
            "source_order": 2,
        })

        check("Create document asset", asset is not None)

        fetched = get_document_asset_by_id(db, asset.id)
        check("Get document asset by ID", fetched is not None)

        assets = get_assets_by_document(db, document.id)
        check("Get assets by document", any(a.id == asset.id for a in assets))

        assets = get_assets_by_version(db, version.id)
        check("Get assets by version", any(a.id == asset.id for a in assets))

        deleted = delete_document_asset(db, asset.id)
        check("Delete document asset", deleted is not None)

        # --------------------------------
        # EXTRACTED TABLE TESTS
        # --------------------------------

        print("\n--- EXTRACTED TABLE ---")

        extracted_table = create_extracted_table(db, {
            "document_id": document.id,
            "version_id": version.id,
            "page_number": 2,
            "table_index": 0,
            "table_title": "Test Table",
            "table_content": {
                "headers": ["Subject", "Marks"],
                "rows": [["Mathematics", "95"]]
            },
            "source_order": 3,
        })

        check("Create extracted table", extracted_table is not None)

        fetched = get_extracted_table_by_id(db, extracted_table.id)
        check("Get extracted table by ID", fetched is not None)

        tables = get_tables_by_document(db, document.id)
        check("Get tables by document", any(t.id == extracted_table.id for t in tables))

        tables = get_tables_by_version(db, version.id)
        check("Get tables by version", any(t.id == extracted_table.id for t in tables))

        deleted = delete_extracted_table(db, extracted_table.id)
        check("Delete extracted table", deleted is not None)

        # --------------------------------
        # INGESTION JOB TESTS
        # --------------------------------

        print("\n--- INGESTION JOB ---")

        job = create_ingestion_job(db, {
            "document_id": document.id,
            "version_id": version.id,
            "status": "pending",
            "stage": "testing",
            "retry_count": 0,
        })

        check("Create ingestion job", job is not None)

        fetched = get_ingestion_job_by_id(db, job.id)
        check("Get ingestion job by ID", fetched is not None)

        jobs = get_jobs_by_document(db, document.id)
        check("Get jobs by document", any(j.id == job.id for j in jobs))

        jobs = get_jobs_by_status(db, "pending")
        check("Get jobs by status", any(j.id == job.id for j in jobs))

        updated = update_ingestion_job(
            db,
            job.id,
            {"status": "processing", "stage": "completed_test"}
        )
        check("Update ingestion job", updated.status == "processing")

        deleted = delete_ingestion_job(db, job.id)
        check("Delete ingestion job", deleted is not None)

        # --------------------------------
        # CONVERSATION TESTS
        # --------------------------------

        print("\n--- CONVERSATION ---")

        conversation = create_conversation(db, {
            "user_id": user.id,
            "title": "Combined CRUD Test Conversation",
            "is_active": True,
        })

        check("Create conversation", conversation is not None)

        fetched = get_conversation_by_id(db, conversation.id)
        check("Get conversation by ID", fetched is not None)

        conversations = get_conversations_by_user(db, user.id)
        check(
            "Get conversations by user",
            any(c.id == conversation.id for c in conversations)
        )

        conversations = get_active_conversations_by_user(db, user.id)
        check(
            "Get active conversations by user",
            any(c.id == conversation.id for c in conversations)
        )

        updated = update_conversation(
            db,
            conversation.id,
            {"title": "Updated Test Conversation"}
        )
        check(
            "Update conversation",
            updated.title == "Updated Test Conversation"
        )

        # --------------------------------
        # MESSAGE TESTS
        # --------------------------------

        print("\n--- MESSAGE ---")

        message = create_message(db, {
            "conversation_id": conversation.id,
            "role": "user",
            "content": "This is a CRUD test message.",
            "retrieved_chunks": [],
            "citations": [],
        })

        check("Create message", message is not None)

        fetched = get_message_by_id(db, message.id)
        check("Get message by ID", fetched is not None)

        messages = get_messages_by_conversation(db, conversation.id)
        check("Get messages by conversation", any(m.id == message.id for m in messages))

        deleted = delete_message(db, message.id)
        check("Delete message", deleted is not None)

        # --------------------------------
        # CLEANUP
        # --------------------------------

        deleted = delete_conversation(db, conversation.id)
        check("Delete conversation", deleted is not None)
        conversation = None

        deleted = delete_document_version(db, version.id)
        check("Delete document version", deleted is not None)
        version = None

        deleted = delete_document(db, document.id)
        check("Delete document", deleted is not None)
        document = None

        deleted = delete_subject(db, subject.id)
        check("Delete temporary subject", deleted is not None)
        subject = None

        deleted = delete_user(db, user.id)
        check("Delete temporary user", deleted is not None)
        user = None

    finally:
        # Fallback cleanup if an earlier assertion or operation fails.
        db.rollback()

        if conversation is not None:
            delete_conversation(db, conversation.id)

        if document is not None:
            delete_document(db, document.id)

        if subject is not None:
            delete_subject(db, subject.id)

        if user is not None:
            delete_user(db, user.id)

def main():
    db = SessionLocal()

    try:
        test_password_security()
        test_jwt_security()
        test_authentication(db)
        test_role_crud(db)
        test_user_crud(db)
        test_subject_crud(db)
        test_remaining_crud(db)

        print("\n================================")
        print("ALL CRUD TESTS PASSED")
        print("================================")

    except Exception as error:
        db.rollback()
        print("\nCRUD TEST FAILED:", error)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()

