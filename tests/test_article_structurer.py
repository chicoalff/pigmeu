from src.workers.article_structurer import generate_fallback_article, validate_markdown_article


def test_validate_markdown_article_valid() -> None:
    markdown_text = (
        "# Review\n\n"
        "## Intro\n\n"
        + ("Texto de apoio " * 220)
        + "\n\n## Analise\n\n"
        + ("Mais texto relevante " * 220)
    )
    report = validate_markdown_article(markdown_text, min_words=100, max_words=2000)
    assert report["valid"] is True
    assert report["h1_count"] == 1
    assert report["h2_count"] >= 2


def test_validate_markdown_article_invalid_headings() -> None:
    markdown_text = "## No H1\n\nTexto simples."
    report = validate_markdown_article(markdown_text, min_words=1, max_words=200)
    assert report["valid"] is False
    assert any("H1" in violation for violation in report["violations"])


def test_generate_fallback_article_is_valid() -> None:
    context = "# Contexto\n\n## Topico\n\n" + ("Texto de contexto " * 120)
    article = generate_fallback_article(
        title="Livro Teste",
        author_name="Autor Teste",
        context_markdown=context,
        topics=["Tema 1", "Tema 2", "Tema 3"],
    )
    report = validate_markdown_article(article, min_words=700, max_words=2600)
    assert report["valid"] is True
