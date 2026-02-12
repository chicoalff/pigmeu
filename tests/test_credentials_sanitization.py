from src.db.repositories import sanitize_credential_document


def test_sanitize_credential_document_removes_secret() -> None:
    doc = {"_id": "1", "name": "OpenAI", "secret": "token", "service": "openai"}
    output = sanitize_credential_document(doc)
    assert output is not None
    assert "secret" not in output
    assert output["name"] == "OpenAI"
