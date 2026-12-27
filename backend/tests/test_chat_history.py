
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.user import User
from app.models.conversation import Conversation
from app.models.message import Message
import app.services.answer_service as answer_service

import traceback

# --------------------------------------------------
# Test configuration
# --------------------------------------------------

TEST_HISTORY_LIMIT = 10

TEST_CITATION_ID = uuid4()

FAKE_CITATIONS = [
    {
        "source_id": "S1",
        "document_id": TEST_CITATION_ID,
        "page_number": 5,
        "chapter_title": "Test Chapter",
        "section_title": "Test Section",
        "excerpt": "This is a test source excerpt.",
    }
]


# --------------------------------------------------
# Mock external dependencies
# --------------------------------------------------

@contextmanager
def mock_answer_dependencies(
    generated_answer=None,
    generation_error=None,
    history_capture=None,
):
    original_retrieve = answer_service.retrieve_relevant_chunks
    original_generate = answer_service.generate_grounded_answer
    original_assets = answer_service.retrieve_assets_for_citations

    def fake_retrieve(**kwargs):
        return [
            {
                "chunk_id": str(uuid4()),
                "chunk_text": "Fake retrieved source material.",
            }
        ]

    def fake_generate(**kwargs):
        history = kwargs.get("conversation_history", [])

        if history_capture is not None:
            history_capture.extend(history)

        if generation_error is not None:
            raise generation_error

        return generated_answer

    def fake_assets(**kwargs):
        return []

    answer_service.retrieve_relevant_chunks = fake_retrieve
    answer_service.generate_grounded_answer = fake_generate
    answer_service.retrieve_assets_for_citations = fake_assets

    try:
        yield
    finally:
        answer_service.retrieve_relevant_chunks = original_retrieve
        answer_service.generate_grounded_answer = original_generate
        answer_service.retrieve_assets_for_citations = original_assets


def make_fake_answer():
    return {
        "answer": "This is a grounded test answer. [S1]",
        "answerable": True,
        "citations": FAKE_CITATIONS,
        "provider": "test",
        "model": "test-model",
    }


# --------------------------------------------------
# Test 1: New conversation and follow-up history
# --------------------------------------------------

def test_new_conversation_and_followup(db, user_id):
    print("\nTEST 1: New conversation and follow-up history")

    result = None

    # First question: create a new conversation.
    with mock_answer_dependencies(
        generated_answer=make_fake_answer(),
    ):
        result = answer_service.answer_student_question(
            db=db,
            question="What are coordination compounds?",
            current_user_id=user_id,
        )

    conversation_id = UUID(result["conversation_id"])

    assert result["answerable"] is True
    assert result["conversation_id"]

    conversation = db.get(Conversation, conversation_id)

    assert conversation is not None
    assert conversation.user_id == user_id
    assert conversation.title == "What are coordination compounds?"

    messages = db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    ).scalars().all()

    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[0].content == "What are coordination compounds?"
    assert messages[1].role == "assistant"

    # Verify citation UUID was serialized before JSONB persistence.
    persisted_citations = messages[1].citations

    assert persisted_citations[0]["document_id"] == str(TEST_CITATION_ID)
    assert persisted_citations[0]["source_id"] == "S1"

    print("  PASS: Conversation created")
    print("  PASS: User message saved")
    print("  PASS: Assistant message saved")
    print("  PASS: Citation UUID serialized and persisted")

    # Add 12 historical messages with deterministic timestamps.
    base_time = datetime.now(timezone.utc) + timedelta(minutes=1)

    expected_history = []

    for index in range(12):
        role = "user" if index % 2 == 0 else "assistant"
        content = f"Historical message {index + 1}"

        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            created_at=base_time + timedelta(seconds=index + 1),
        )

        db.add(message)
        expected_history.append(
            {
                "role": role,
                "content": content,
            }
        )

    db.commit()

    # Follow-up question: same conversation.
    captured_history = []

    with mock_answer_dependencies(
        generated_answer=make_fake_answer(),
        history_capture=captured_history,
    ):
        followup_result = answer_service.answer_student_question(
            db=db,
            question="Can you explain that further?",
            current_user_id=user_id,
            conversation_id=conversation_id,
        )

    assert followup_result["conversation_id"] == str(conversation_id)

    # The latest 10 messages should be the last 10 seeded messages.
    expected_latest_history = expected_history[-TEST_HISTORY_LIMIT:]

    print("\n  HISTORY DEBUG")
    print(f"  Expected messages: {TEST_HISTORY_LIMIT}")
    print(f"  Actual messages: {len(captured_history)}")

    print("\n  Expected history:")
    for message in expected_latest_history:
        print(f"    {message}")

    print("\n  Actual history:")
    for message in captured_history:
        print(f"    {message}")

    assert len(captured_history) == TEST_HISTORY_LIMIT
    assert captured_history == expected_latest_history

    # Confirm both new messages were persisted.
    total_messages = db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
    ).scalars().all()

    assert len(total_messages) == 16

    print("  PASS: Follow-up reused the same conversation")
    print("  PASS: Latest 10 messages retrieved")
    print("  PASS: History order is chronological")
    print("  PASS: New follow-up messages persisted")

    return conversation_id


# --------------------------------------------------
# Test 2: Conversation ownership isolation
# --------------------------------------------------

def test_conversation_ownership(db, first_user_id, second_user_id):
    print("\nTEST 2: Conversation ownership isolation")

    conversation = Conversation(
        user_id=second_user_id,
        title="Another user's conversation",
        is_active=True,
    )

    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    conversation_id = conversation.id

    try:
        with mock_answer_dependencies(
            generated_answer=make_fake_answer(),
        ):
            try:
                answer_service.answer_student_question(
                    db=db,
                    question="Try to access another conversation",
                    current_user_id=first_user_id,
                    conversation_id=conversation_id,
                )

                raise AssertionError(
                    "Expected HTTP 404 for another user's conversation."
                )

            except HTTPException as exc:
                assert exc.status_code == 404

        print("  PASS: Unauthorized conversation access rejected")

    finally:
        db.rollback()

    return conversation_id


# --------------------------------------------------
# Test 3: Failed generation does not create a conversation
# --------------------------------------------------

def test_generation_failure(db, user_id):
    print("\nTEST 3: Generation failure handling")

    existing_conversations = db.execute(
        select(Conversation.id).where(
            Conversation.user_id == user_id
        )
    ).scalars().all()

    existing_ids = set(existing_conversations)

    with mock_answer_dependencies(
        generation_error=RuntimeError("Simulated LLM failure"),
    ):
        try:
            answer_service.answer_student_question(
                db=db,
                question="This question should fail",
                current_user_id=user_id,
            )

            raise AssertionError(
                "Expected simulated generation failure."
            )

        except RuntimeError as exc:
            assert str(exc) == "Simulated LLM failure"

    db.rollback()

    current_conversations = db.execute(
        select(Conversation.id).where(
            Conversation.user_id == user_id
        )
    ).scalars().all()

    current_ids = set(current_conversations)

    assert current_ids == existing_ids

    print("  PASS: Generation failure propagated")
    print("  PASS: No incomplete conversation created")


# --------------------------------------------------
# Main test runner
# --------------------------------------------------

def run_tests():
    db = SessionLocal()

    created_conversation_ids = []

    passed = 0
    failed = 0

    try:
        # Use existing database users.
        users = db.execute(
            select(User.id).order_by(User.id).limit(2)
        ).scalars().all()

        if len(users) < 2:
            raise RuntimeError(
                "At least two existing users are required. "
                "No test users will be created automatically."
            )

        first_user_id = users[0]
        second_user_id = users[1]

        print("=" * 65)
        print("CHAT HISTORY INTEGRATION TESTS")
        print("=" * 65)

        tests = [
            (
                "New conversation and follow-up",
                lambda: test_new_conversation_and_followup(
                    db,
                    first_user_id,
                ),
            ),
            (
                "Conversation ownership",
                lambda: test_conversation_ownership(
                    db,
                    first_user_id,
                    second_user_id,
                ),
            ),
            (
                "Generation failure",
                lambda: test_generation_failure(
                    db,
                    first_user_id,
                ),
            ),
        ]

        for test_name, test_function in tests:
            try:
                db.rollback()

                result = test_function()

                if isinstance(result, UUID):
                    created_conversation_ids.append(result)

                passed += 1

            except Exception as exc:
                db.rollback()
                failed += 1

                print(f"\n  FAIL: {test_name}")
                print(f"  Error: {type(exc).__name__}: {exc}")

                traceback.print_exc()

        print("\n" + "=" * 65)
        print("TEST SUMMARY")
        print("=" * 65)
        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        print(f"Total:  {passed + failed}")

    finally:
        # Delete only conversations created by this test.
        try:
            db.rollback()

            for conversation_id in created_conversation_ids:
                conversation = db.get(
                    Conversation,
                    conversation_id,
                )

                if conversation is not None:
                    db.delete(conversation)

            db.commit()

            print("\nTest conversation cleanup completed.")

        except Exception as exc:
            db.rollback()
            print(f"\nWARNING: Test cleanup failed: {exc}")

        db.close()

    if failed:
        raise SystemExit(1)

    print("\nALL CHAT HISTORY TESTS PASSED")


if __name__ == "__main__":
    run_tests()
