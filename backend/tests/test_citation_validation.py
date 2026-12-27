
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.services.answer_generation import (
    ABSTENTION_MESSAGE,
    _build_citations,
    _get_cited_source_ids,
    _remove_unknown_citation_labels,
    generate_grounded_answer,
)


def sample_chunk():
    return {
        "chunk_id": "chunk-001",
        "document_id": "document-001",
        "version_id": "version-001",
        "subject_id": "subject-001",
        "subject_name": "Biology",
        "document_title": "Animal Kingdom",
        "file_name": "Animal Kingdom.pdf",
        "page_number": 7,
        "chapter_title": "Animal Kingdom",
        "section_title": "Phylum Arthropoda",
        "section_path": "Animal Kingdom/Arthropoda",
        "source_order": 91,
        "source_start_offset": 1200,
        "source_end_offset": 1650,
        "chunk_text": (
            "Arthropods have jointed appendages and a "
            "chitinous exoskeleton."
        ),
    }


def fake_groq_response(answer, answerable=True):
    response_content = {
        "answerable": answerable,
        "answer": answer,
        "citation_ids": [],
    }

    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(response_content)
                )
            )
        ]
    )


class TestCitationValidation(unittest.TestCase):

    def test_remove_unknown_citation_labels(self):
        answer = (
            "Arthropods have jointed appendages [S1] [S99]."
        )

        result = _remove_unknown_citation_labels(
            answer,
            {"S1"},
        )

        self.assertEqual(
            result,
            "Arthropods have jointed appendages [S1].",
        )

    def test_get_cited_source_ids(self):
        answer = (
            "Arthropods have an exoskeleton [S2] "
            "and jointed legs [S1]."
        )

        result = _get_cited_source_ids(
            answer,
            {"S1", "S2"},
        )

        self.assertEqual(result, ["S1", "S2"])

    def test_invalid_citation_ids_are_not_returned(self):
        answer = "Arthropods have jointed legs [S99]."

        cleaned = _remove_unknown_citation_labels(
            answer,
            {"S1"},
        )

        citation_ids = _get_cited_source_ids(
            cleaned,
            {"S1"},
        )

        self.assertNotIn("[S99]", cleaned)
        self.assertEqual(citation_ids, [])

    def test_build_citations_contains_exact_passage(self):
        chunk = sample_chunk()

        citations = _build_citations(
            ["S1"],
            {"S1": chunk},
        )

        self.assertEqual(len(citations), 1)
        self.assertEqual(
            citations[0]["supporting_passage"],
            chunk["chunk_text"],
        )
        self.assertEqual(
            citations[0]["chunk_id"],
            chunk["chunk_id"],
        )
        self.assertEqual(
            citations[0]["page_number"],
            chunk["page_number"],
        )
        self.assertEqual(
            citations[0]["source_start_offset"],
            1200,
        )
        self.assertEqual(
            citations[0]["source_end_offset"],
            1650,
        )

    @patch(
        "app.services.answer_generation.get_groq_client"
    )
    def test_generation_removes_unknown_citation(
        self,
        mock_get_groq_client,
    ):
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: fake_groq_response(
                        "Arthropods have jointed appendages "
                        "[S1] [S99]."
                    )
                )
            )
        )

        mock_get_groq_client.return_value = fake_client

        result = generate_grounded_answer(
            question=(
                "What are the characteristics of Arthropoda?"
            ),
            retrieved_chunks=[sample_chunk()],
        )

        self.assertTrue(result["answerable"])
        self.assertIn("[S1]", result["answer"])
        self.assertNotIn("[S99]", result["answer"])
        self.assertEqual(len(result["citations"]), 1)

    @patch(
        "app.services.answer_generation.get_groq_client"
    )
    def test_generation_abstains_without_valid_citations(
        self,
        mock_get_groq_client,
    ):
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: fake_groq_response(
                        "Arthropods have jointed appendages [S99]."
                    )
                )
            )
        )

        mock_get_groq_client.return_value = fake_client

        result = generate_grounded_answer(
            question=(
                "What are the characteristics of Arthropoda?"
            ),
            retrieved_chunks=[sample_chunk()],
        )

        self.assertFalse(result["answerable"])
        self.assertEqual(
            result["answer"],
            ABSTENTION_MESSAGE,
        )
        self.assertEqual(result["citations"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
