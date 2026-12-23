"""Exercise promotion and rollback against Langfuse and local Ollama."""

from uuid import uuid4

import library_prompts


def test_production_label_changes_between_questions(monkeypatch):
    # Keep the user's prompt and its labels untouched.
    name = f"test-library-{uuid4().hex}"
    monkeypatch.setattr(library_prompts, "PROMPT_NAME", name)
    client = library_prompts.langfuse
    question = "How long can I borrow a book?"

    library_prompts._create_demo_prompts()
    try:
        version, answer = library_prompts.ask(question)
        assert version == 1 and "14 days" in answer.lower()

        client.update_prompt(name=name, version=2, new_labels=["production"])
        library_prompts._create_demo_prompts()
        version, answer = library_prompts.ask(question)
        assert version == 2 and "14 días" in answer.lower()

        client.update_prompt(name=name, version=1, new_labels=["production"])
        version, answer = library_prompts.ask(question)
        assert version == 1 and "14 days" in answer.lower()
    finally:
        client.api.prompts.delete(name)
