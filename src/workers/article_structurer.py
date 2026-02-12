from __future__ import annotations

import re
from datetime import datetime, timezone

import markdown as md


def build_fallback_context(
    *,
    title: str,
    author_name: str,
    textual_information: str | None,
    book_description: str | None,
    link_summaries: list[dict],
) -> str:
    sections = [
        f"# Contexto editorial: {title}",
        "",
        f"Autor: {author_name}",
        f"Data de geração: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Visão geral do livro",
        book_description or "Sem descrição detalhada disponível nas fontes externas.",
        "",
        "## Objetivos do review",
        "- Explicar a proposta central do livro.",
        "- Destacar valor prático para o leitor.",
        "- Pontuar limitações e pontos de atenção.",
    ]

    if textual_information:
        sections.extend(["", "## Notas fornecidas pelo operador", textual_information.strip()])

    if link_summaries:
        sections.append("")
        sections.append("## Referências complementares")
        for item in link_summaries:
            sections.extend(
                [
                    f"### {item.get('title') or item.get('url')}",
                    item.get("summary") or "Sem conteúdo resumido.",
                    "",
                ]
            )

    return "\n".join(sections).strip()


def extract_topics(markdown_content: str, count: int = 3) -> list[str]:
    lines = [line.strip() for line in markdown_content.splitlines() if line.strip()]
    heading_topics = [line.lstrip("# ").strip() for line in lines if line.startswith("## ")]
    topics = [topic for topic in heading_topics if topic and not topic.lower().startswith("contexto")]

    if len(topics) >= count:
        return topics[:count]

    base_defaults = [
        "Proposta e premissa do livro",
        "Aprendizados práticos para o leitor",
        "Pontos fortes, limitações e recomendação final",
    ]

    for item in base_defaults:
        if item not in topics:
            topics.append(item)
        if len(topics) >= count:
            break
    return topics[:count]


def generate_fallback_article(
    *,
    title: str,
    author_name: str,
    context_markdown: str,
    topics: list[str],
) -> str:
    def _flatten_headings(value: str) -> str:
        return re.sub(r"(?m)^#{1,6}\s*", "", value or "")

    intro = (
        f"# Review de {title}\n\n"
        f"{title} é uma obra de {author_name} que combina reflexão e aplicação prática. "
        "Este review foi estruturado para oferecer uma leitura objetiva sobre proposta, "
        "benefícios, limitações e cenário ideal de leitura."
    )

    body_parts: list[str] = [intro]
    topic_list = topics or [
        "Proposta central e contexto",
        "Aplicações e público ideal",
        "Pontos fortes e limitações",
    ]

    for idx, topic in enumerate(topic_list, start=1):
        body_parts.append(f"\n## {topic}\n")
        body_parts.append(
            (
                f"{title} aborda {topic.lower()} com foco em progressão clara de ideias. "
                "A construção do conteúdo favorece leitores que buscam compreensão prática, "
                "com exemplos que ajudam a converter teoria em decisão. "
                "Ao longo do texto, percebe-se uma tentativa de equilibrar profundidade com "
                "objetividade, sem perder consistência argumentativa."
            )
        )
        body_parts.append(
            (
                "Do ponto de vista editorial, vale observar como os conceitos são apresentados "
                "em camadas: primeiro um enquadramento geral, depois aplicações e por fim "
                "implicações para cenários reais. Essa estrutura facilita revisão e comparação "
                "com obras similares do mesmo nicho."
            )
        )
        body_parts.append(
            (
                "Para leitores iniciantes, esse formato reduz barreiras de entendimento e "
                "permite capturar rapidamente os conceitos centrais sem sacrificar contexto. "
                "Para leitores avançados, a utilidade aparece na organização do raciocínio, "
                "que oferece uma base eficiente para contraste com outras abordagens e "
                "para decisão sobre aplicabilidade no próprio cenário."
            )
        )
        body_parts.append(f"\n### Leitura crítica {idx}\n")
        body_parts.append(
            (
                f"Quando analisamos {topic.lower()}, o material demonstra utilidade para quem "
                "precisa tomar decisões com base em repertório confiável. "
                "Ainda assim, alguns trechos poderiam aprofundar exemplos de exceção e limites "
                "de aplicação, algo relevante para leitores avançados."
            )
        )
        body_parts.append(
            (
                "Em termos de estilo, a narrativa busca equilíbrio entre didatismo e ritmo. "
                "Esse equilíbrio é positivo para retenção, mas também exige atenção para evitar "
                "generalizações excessivas. Em uma avaliação final, a seção cumpre bem o papel "
                "de orientar o leitor sobre ganhos práticos e limites reais do conteúdo."
            )
        )

    body_parts.append("\n## Conclusão\n")
    body_parts.append(
        (
            f"Como review, {title} se posiciona como leitura recomendada para quem quer avançar "
            "com método e visão prática. O equilíbrio entre fundamentos e aplicação torna a obra "
            "valiosa em contextos de estudo, trabalho e tomada de decisão. "
            "A recomendação final é positiva, com ressalva para leitores que esperam cobertura "
            "extremamente técnica em todos os tópicos."
        )
    )
    body_parts.append("\n## Base de contexto utilizada\n")
    body_parts.append(_flatten_headings(context_markdown)[:1600])

    return "\n\n".join(body_parts).strip()


def validate_markdown_article(markdown_text: str, *, min_words: int = 700, max_words: int = 2600) -> dict:
    h1_count = len(re.findall(r"(?m)^#\s+.+$", markdown_text))
    h2_count = len(re.findall(r"(?m)^##\s+.+$", markdown_text))
    h3_count = len(re.findall(r"(?m)^###\s+.+$", markdown_text))
    words = re.findall(r"\b[\w'-]+\b", markdown_text, flags=re.UNICODE)
    word_count = len(words)

    violations: list[str] = []
    if h1_count != 1:
        violations.append("Article must contain exactly one H1 heading.")
    if h2_count < 2:
        violations.append("Article should contain at least two H2 headings.")
    if word_count < min_words or word_count > max_words:
        violations.append(f"Word count out of range ({min_words}-{max_words}).")

    return {
        "valid": len(violations) == 0,
        "h1_count": h1_count,
        "h2_count": h2_count,
        "h3_count": h3_count,
        "word_count": word_count,
        "min_words": min_words,
        "max_words": max_words,
        "violations": violations,
    }


def markdown_to_html(markdown_text: str) -> str:
    return md.markdown(markdown_text, extensions=["extra", "sane_lists"])
