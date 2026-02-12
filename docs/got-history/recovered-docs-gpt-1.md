A seguir está a reconstrução técnica solicitada.

---

# 1️⃣ Estrutura de Pastas Sugerida (Reconstrução Consolidada)

Baseada nos históricos recuperados + plano de evolução identificado.

```
pigmeu/
│
├── src/
│   │
│   ├── api/                          # Camada HTTP (FastAPI)
│   │   ├── ingest.py                 # Endpoint de submissão de livros
│   │   ├── tasks.py                  # Listagem, status e geração
│   │   ├── publishing.py             # (Planejado) publicação WordPress
│   │   └── dependencies.py           # Injeção de dependências
│   │
│   ├── workers/                      # Workers Celery (pipeline assíncrono)
│   │   ├── scraper_tasks.py          # Scraping + geração contexto/artigo
│   │   ├── article_structurer.py     # (Planejado) validação estrutural
│   │   ├── link_tasks.py             # (Planejado) links externos
│   │   ├── publishing_tasks.py       # (Planejado) WordPress
│   │   └── worker.py                 # Configuração Celery
│   │
│   ├── scrapers/                     # Camada de scraping
│   │   ├── amazon.py
│   │   ├── goodreads.py
│   │   ├── web_scraper.py
│   │   ├── link_finder.py            # (Planejado)
│   │   └── wordpress_client.py       # (Planejado)
│   │
│   ├── db/
│   │   ├── connection.py             # Conexão MongoDB
│   │   └── repositories.py           # Repository Pattern
│   │
│   ├── models/
│   │   ├── schemas.py
│   │   ├── enums.py
│   │   └── domain models
│   │
│   ├── config.py                     # Configurações via .env
│   ├── logger.py
│   └── app.py                        # Inicialização FastAPI
│
├── scripts/
│   ├── seed_prompts.py               # Inicialização de prompts
│   └── migrate.py
│
├── static/                           # Dashboard frontend
│   ├── app.js
│   └── templates/html
│
├── docker-compose.yml                # Infra (Mongo + Redis)
├── requirements.txt
└── README.md
```

---

# 2️⃣ Documento de Requisitos e Funcionalidades

---

# Documento de Requisitos do Sistema

## Projeto: PIGMEU

Versão reconstruída: 1.0

---

# 1. Visão Geral

## 1.1 Objetivo do Sistema

O PIGMEU é um sistema automatizado para:

* Receber livros via URL (principalmente Amazon)
* Extrair metadados
* Gerar contexto estruturado
* Produzir artigo SEO otimizado
* Publicar automaticamente no WordPress
* Gerenciar fluxo editorial via dashboard

---

# 2. Escopo

## Incluído

* Scraping de metadados
* Enriquecimento com Goodreads
* Geração de conhecimento contextual
* Geração de artigo completo
* Validação estrutural do artigo
* Publicação automatizada
* Monitoramento e retry de tarefas

## Fora do escopo (v1)

* Edição manual colaborativa
* CMS próprio
* Sistema multiusuário avançado
* Controle financeiro

---

# 3. Requisitos Funcionais

---

## RF-01 — Submissão de Livro

**Descrição:**
O sistema deve permitir submissão de livro via URL Amazon.

**Entrada:**

* Título
* Autor
* URL Amazon
* Links opcionais

**Saída:**

* Registro na collection `submissions`
* Status inicial: `pending_scrape`

---

## RF-02 — Scraping Amazon

**Descrição:**
Extrair metadados do produto Amazon.

**Dados extraídos:**

* Título
* Autores
* ISBN
* Páginas
* Publisher
* Preço
* Rating
* ASIN
* Idioma

**Resultado:**
Atualização da collection `books`.

---

## RF-03 — Scraping Goodreads

**Descrição:**
Buscar rating e reviews no Goodreads.

**Comportamento:**

* Não bloqueia pipeline se falhar.
* Atualiza `goodreads_data`.

---

## RF-04 — Geração de Contexto

**Descrição:**
Gerar base estruturada em Markdown para uso posterior.

**Formato esperado:**

* Overview
* Key Concepts
* Technical Details
* Target Audience
* Takeaways

**Origem:**
Prompt armazenado no banco.

---

## RF-05 — Extração de Tópicos

**Descrição:**
Extrair 3 tópicos principais do livro.

**Formato JSON:**

```
{
  topics: [
    { name, description, subtopics[] }
  ]
}
```

---

## RF-06 — Geração de Artigo

**Descrição:**
Produzir artigo SEO otimizado.

**Requisitos estruturais:**

* 1 H1
* 8 H2
* 1 H2 com 2–4 H3
* 800–1333 palavras
* Parágrafos 50–100 palavras

---

## RF-07 — Validação Estrutural

O sistema deve validar:

* Word count total
* Word count por seção
* Hierarquia correta de headings
* Número mínimo de H2

---

## RF-08 — Busca e Sumarização de Links

**Descrição:**
Buscar links externos relevantes e gerar resumos estruturados.

**Persistência:**
Collection `summaries`.

---

## RF-09 — Publicação WordPress

**Descrição:**
Publicar artigo via REST API.

**Campos enviados:**

* Title
* HTML content
* Tags
* Categorias
* Metadados SEO

**Persistir:**

* wordpress_post_id
* wordpress_url

---

## RF-10 — Dashboard

O sistema deve permitir:

* Listagem paginada
* Filtro por status
* Busca por título
* Visualização de progresso
* Retry de tarefas
* Trigger manual de geração

---

## RF-11 — Retry de Tarefa

Permitir reprocessar tarefas com erro.

---

## RF-12 — Métricas

Endpoint `/stats` deve retornar:

* Total de tarefas
* Taxa de sucesso
* Tempo médio de geração
* Taxa de falha

---

# 4. Requisitos Não Funcionais

---

## RNF-01 — Confiabilidade

* Retry automático até 3 vezes
* Backoff exponencial

---

## RNF-02 — Resiliência

* Fallback local caso OpenAI indisponível
* Goodreads não bloqueia pipeline

---

## RNF-03 — Escalabilidade

* Arquitetura assíncrona (Celery + Redis)
* Separação API e Workers

---

## RNF-04 — Observabilidade

* Logs estruturados
* Rastreamento por submission_id
* Controle de status granular

---

## RNF-05 — Extensibilidade

* Prompts armazenados no banco
* Arquitetura modular de tasks
* Possibilidade de adicionar novos scrapers

---

# 5. Modelo de Estados do Submission

```
pending_scrape
scraping_amazon
scraping_goodreads
context_generation
context_generated
pending_article
article_generated
ready_for_review
approved
published
scraping_failed
```

---

# 6. Entidades Principais

## submissions

Controle do pipeline.

## books

Metadados extraídos.

## knowledge_base

Markdown estruturado.

## articles

Artigos finais.

## prompts

Prompts versionáveis.

## credentials

Chaves externas (OpenAI).

## summaries (planejado)

Resumos externos.

---

# 7. Fluxo Completo do Sistema

```
Submit
  ↓
Amazon Scrape
  ↓
Goodreads
  ↓
Context Generation
  ↓
Topic Extraction
  ↓
Article Generation
  ↓
Validation
  ↓
Publish (optional)
```

---

# 8. Riscos Técnicos Identificados

1. Dependência forte do scraping Amazon
2. Uso legado da API OpenAI
3. Falta de ArticleStructurer completo
4. Validação estrutural ainda não implementada
5. Possível conflito async + Celery

---

# 9. Roadmap Técnico Natural

Fase 1 — Hardening

* Implementar ArticleStructurer
* Implementar validação rigorosa

Fase 2 — Enriquecimento

* LinkFinder
* Summaries
* RAG light

Fase 3 — Automação Editorial

* WordPress publishing
* Métricas
* Retry robusto

Fase 4 — Escala

* Multiusuário
* Multi-site
* Cluster de workers

---
