# SRS — Software Requirements Specification (IEEE 830 / ISO/IEC/IEEE 29148)

**Projeto:** PIGMEU
**Versão:** 1.0 (reconstruída a partir de históricos)
**Data:** 2026-02-12
**Autor:** Chico Alff

> Observação: este SRS foi reconstruído com base em evidências parciais (históricos de agentes, tasks, prompts e fluxos). Itens marcados como **[ASSUNÇÃO]** devem ser confirmados no código/infra reconstruída.

---

## 1. Introdução

### 1.1 Propósito

Este documento especifica, em formato IEEE, os requisitos do sistema **PIGMEU**, destinado à automação de produção editorial (contexto + artigo SEO) a partir de fontes externas (ex.: Amazon/Goodreads) com publicação opcional em WordPress.

### 1.2 Escopo

O PIGMEU:

* Recebe submissões de livros (URL e metadados mínimos).
* Extrai e enriquece dados via scraping.
* Gera um **contexto estruturado** (Markdown) com LLM (com fallback).
* Gera um **artigo SEO** (Markdown/HTML) a partir do contexto.
* Oferece dashboard e endpoints para acompanhar status, reprocessar tarefas e publicar no WordPress.

**Entregas principais:**

* API (FastAPI) para controle do pipeline.
* Workers assíncronos (Celery) para scraping e geração.
* Persistência (MongoDB) das entidades do domínio.
* Infra de fila/cache (Redis).
* Integração com OpenAI e WordPress.

### 1.3 Definições, Acrônimos e Abreviações

* **LLM**: Large Language Model.
* **Pipeline**: sequência de tarefas (scrape → contexto → artigo → publicação).
* **Submission**: registro de uma solicitação (um “job”) para processar um livro.
* **KB / Knowledge Base**: contexto estruturado gerado para o livro.
* **SEO**: Search Engine Optimization.
* **H1/H2/H3**: headings de HTML/Markdown.
* **Idempotência**: reprocessar sem duplicar/inconsistir estado.
* **Worker**: processo assíncrono que executa tasks.

### 1.4 Referências

* IEEE 830 (SRS) / ISO/IEC/IEEE 29148 (Requirements Engineering).

### 1.5 Visão Geral do Documento

Seção 2 descreve o produto e seu contexto; Seção 3 define requisitos específicos (funcionais e não-funcionais); Seção 4 traz apêndices e matrizes.

---

## 2. Descrição Geral

### 2.1 Perspectiva do Produto

O PIGMEU é um sistema distribuído com:

* Camada API (sincrona) para controle/consulta.
* Camada Workers (assíncrona) para scraping, geração e publicação.
* Persistência no MongoDB com padrão de repositórios.
* Fila/coordenação com Redis.

### 2.2 Funções do Produto (alto nível)

1. Ingestão de submissões de livros.
2. Scraping de metadados (Amazon) e enriquecimento (Goodreads).
3. Geração de contexto estruturado para suporte à escrita.
4. Geração de artigo SEO seguindo regras editoriais.
5. Validação estrutural do artigo.
6. Busca/sumarização de links externos **[ASSUNÇÃO: planejado]**.
7. Publicação em WordPress **[ASSUNÇÃO: planejado/parcial]**.
8. Dashboard: status, filtros, busca, retry e métricas.

### 2.3 Classes de Usuário e Características

* **Editor/Operador**: inicia submissões, revisa e publica.
* **Administrador Técnico**: gerencia credenciais, prompts e infraestrutura.
* **Automação/Agente**: integrações programáticas via API.

### 2.4 Ambiente Operacional

* Linux (containers sugeridos).
* Serviços: MongoDB, Redis, Workers Celery, API FastAPI.
* Integrações externas: OpenAI API, WordPress REST API, fontes web (Amazon/Goodreads).

### 2.5 Restrições de Design e Implementação

* Processamento assíncrono por tasks.
* Persistência em MongoDB.
* Prompts versionáveis e armazenados como dados.
* Uso de retries e backoff para tarefas instáveis (scraping/LLM).
* Conteúdo gerado deve respeitar restrições editoriais (H2/H3/word count).

### 2.6 Documentação do Usuário

**[ASSUNÇÃO]** README + guia de operação do dashboard e endpoints.
**[ASSUNÇÃO]** Guia de provisionamento (.env, docker-compose, seeds).

### 2.7 Suposições e Dependências

* Amazon/Goodreads podem bloquear scraping (CAPTCHA/rate limit).
* OpenAI API pode falhar/variar latência.
* WordPress exige autenticação e permissões.
* O pipeline deve suportar reprocessamento com consistência de estado.

---

## 3. Requisitos Específicos

### 3.1 Interfaces Externas

#### 3.1.1 Interface de Usuário (UI)

* Dashboard web (estático) para:

  * Listar submissões.
  * Filtrar por status.
  * Visualizar progresso e logs resumidos.
  * Disparar geração (contexto/artigo) manualmente.
  * Reprocessar tarefas com falha.
  * Publicar em WordPress (quando habilitado).

#### 3.1.2 Interface de Hardware

* Não aplicável.

#### 3.1.3 Interfaces de Software

* **MongoDB**: armazenamento primário.
* **Redis**: broker/cache para Celery.
* **OpenAI API**: geração de contexto e artigo.
* **WordPress REST API**: publicação.
* **HTTP(s)**: acesso às páginas de scraping.

#### 3.1.4 Interfaces de Comunicação

* REST/JSON para API.
* Mensageria Celery via Redis.
* HTTP(s) para scraping e integrações.

---

### 3.2 Requisitos Funcionais (RF)

> Convenção: **RF-XXX** com prioridade (P0 alto / P1 médio / P2 baixo) e critério de aceitação.

#### RF-001 — Submeter livro (Ingestão) (P0)

**Descrição:** Criar uma submissão para processar um livro.
**Entradas mínimas:** URL Amazon (ou identificador equivalente), título e autor opcionais.
**Saídas:** `submission_id`, status inicial.

**Critérios de aceitação:**

* Ao submeter, um registro é persistido em `submissions`.
* Status inicial é `pending_scrape` (ou equivalente).
* O sistema retorna `submission_id`.

---

#### RF-002 — Orquestrar pipeline de scraping (P0)

**Descrição:** Iniciar cadeia de tasks (Amazon → Goodreads).
**Critérios de aceitação:**

* A submissão transita para `scraping_amazon`.
* Ao concluir Amazon, inicia Goodreads.
* Falha em Goodreads não interrompe pipeline; registra erro e prossegue quando aplicável.

---

#### RF-003 — Scraping Amazon (P0)

**Descrição:** Extrair metadados do livro a partir da página Amazon.
**Dados esperados (mínimo):**

* título, autor(es), ISBN/ASIN (quando disponível), editora, idioma, páginas, rating/preço (se obtível).

**Critérios de aceitação:**

* Persistir `book` associado ao `submission_id`.
* Se falhar, status vira `scraping_failed` e registra diagnóstico.

---

#### RF-004 — Scraping Goodreads (P1)

**Descrição:** Enriquecer dados do livro (rating/reviews/descrição).
**Critérios de aceitação:**

* Persistir dados enriquecidos no `book`.
* Em falha, registrar erro, mas não bloquear geração de contexto.

---

#### RF-005 — Gerar contexto (P0)

**Descrição:** Gerar contexto estruturado (Markdown) para o livro.
**Fonte:** prompt do repositório de prompts (purpose “context”).
**Fallback:** se credencial LLM ausente, gerar contexto simplificado.

**Critérios de aceitação:**

* Status transita: `context_generation` → `context_generated`.
* Contexto é persistido em `knowledge_base` e vinculado ao livro/submissão.
* Fallback gera conteúdo mínimo e marca `generated_by=fallback` **[ASSUNÇÃO]**.

---

#### RF-006 — Extrair tópicos (P1)

**Descrição:** Identificar tópicos principais do livro (ex.: 3 tópicos com sub-tópicos).
**Critérios de aceitação:**

* Persistir estrutura de tópicos associada à submissão/livro.
* Em falha, sistema continua com artigo usando apenas contexto.

---

#### RF-007 — Gerar artigo SEO (P0)

**Descrição:** Gerar artigo completo com base em título/autor/contexto.
**Fonte:** prompt do repositório (purpose “article”).
**Fallback:** gerar artigo mínimo quando LLM indisponível.

**Critérios de aceitação:**

* Persistir artigo em `articles`.
* Status transita para `article_generated`.
* Artigo inclui H1 e múltiplos H2/H3 conforme regras editoriais.

---

#### RF-008 — Validar estrutura editorial do artigo (P0)

**Descrição:** Validar regras editoriais do texto gerado:

* 800–1333 palavras
* 8 H2
* pelo menos 1 H2 contendo 2–4 H3
* parágrafos ~50–100 palavras (heurística)

**Critérios de aceitação:**

* Se aprovado, status → `ready_for_review`.
* Se falhar, registrar relatório de validação (erros e métricas) e status → `article_invalid` **[ASSUNÇÃO: estado adicional]** ou manter `article_generated` com flag.

---

#### RF-009 — Publicar no WordPress (P1)

**Descrição:** Converter Markdown em HTML e publicar via REST API.
**Critérios de aceitação:**

* Criar post no WordPress e retornar `wordpress_post_id` e URL.
* Status → `published`.
* Persistir metadados de publicação no artigo.

---

#### RF-010 — Consultar tasks/submissions (P0)

**Descrição:** Listar e consultar detalhes e status.
**Critérios de aceitação:**

* `GET /tasks` lista paginado + filtros por status.
* `GET /tasks/{id}` retorna status, timestamps, erros e links para artefatos.

---

#### RF-011 — Atualizar submissão (PATCH) (P1)

**Descrição:** Permitir correção manual de metadados antes de gerar artigo.
**Critérios de aceitação:**

* Atualiza campos permitidos (título, autor, URLs, flags).
* Registra audit trail **[ASSUNÇÃO]**.

---

#### RF-012 — Reprocessar tarefas (Retry) (P1)

**Descrição:** Reexecutar scraping/context/article/publish para uma submissão.
**Critérios de aceitação:**

* Endpoint inicia a task e registra nova tentativa.
* Idempotência: não duplica entidades indevidamente.

---

#### RF-013 — Métricas (P2)

**Descrição:** Expor métricas agregadas:

* total por status, taxa de sucesso, tempo médio, falhas por etapa.

**Critérios de aceitação:**

* `GET /stats` retorna KPIs e séries básicas **[ASSUNÇÃO]**.

---

### 3.3 Requisitos Não Funcionais (RNF)

#### RNF-001 — Confiabilidade (P0)

* Tasks devem implementar retry automático (≥ 3 tentativas) com backoff exponencial.
* Falhas devem ser persistidas com diagnóstico.

#### RNF-002 — Disponibilidade (P1)

* Sistema deve suportar reinício de workers/API sem corromper estado.

#### RNF-003 — Consistência / Idempotência (P0)

* Reexecução de tasks não deve gerar duplicação de artigos/KB sem controle.
* Estados do pipeline devem ser transações lógicas: update atômico por etapa (best-effort no Mongo).

#### RNF-004 — Performance (P1)

* API deve responder consultas de listagem/detalhe em < 500ms (p95) **[ASSUNÇÃO]**.
* Tasks de LLM devem registrar latência e tokens **[ASSUNÇÃO]**.

#### RNF-005 — Observabilidade (P0)

* Logs estruturados por `submission_id`.
* Registro de timestamps por etapa (start/end).
* Registro de exceções e stack trace.

#### RNF-006 — Segurança (P0)

* Credenciais (OpenAI/WordPress) devem ser armazenadas de forma segura (env/secret store) e nunca logadas.
* Endpoints sensíveis protegidos por autenticação **[ASSUNÇÃO]**.

#### RNF-007 — Manutenibilidade (P0)

* Código modular por camadas: `api/`, `workers/`, `scrapers/`, `db/`, `models/`.
* Prompts versionáveis como dados, com seed scripts.

#### RNF-008 — Portabilidade (P1)

* Execução via Docker Compose com Mongo + Redis + API + Worker **[ASSUNÇÃO]**.

---

### 3.4 Requisitos de Dados

#### 3.4.1 Entidades mínimas

* `submissions`: controle do pipeline (status, tentativas, timestamps, erros).
* `books`: metadados (Amazon/Goodreads).
* `knowledge_base`: contexto Markdown (e metadados).
* `articles`: conteúdo final (Markdown/HTML, validação, status editorial).
* `prompts`: prompt templates (purpose, version, content).
* `credentials`: credenciais externas (OpenAI, WordPress).

#### 3.4.2 Estados do pipeline (mínimo)

* `pending_scrape`
* `scraping_amazon`
* `scraping_goodreads`
* `context_generation`
* `context_generated`
* `pending_article`
* `article_generated`
* `ready_for_review`
* `approved` **[ASSUNÇÃO]**
* `published`
* `scraping_failed`

---

### 3.5 Regras de Negócio e Validações

1. Goodreads é enriquecimento; não pode bloquear a entrega do artigo.
2. Artigo deve respeitar estrutura editorial (H2/H3/wordcount).
3. Sem credencial LLM, pipeline deve gerar artefatos mínimos (fallback).
4. Publicação só pode ocorrer com artigo válido e aprovado **[ASSUNÇÃO]**.

---

### 3.6 Casos de Uso (resumo)

* **UC-01 Submeter Livro**
* **UC-02 Executar Scraping**
* **UC-03 Gerar Contexto**
* **UC-04 Gerar Artigo**
* **UC-05 Validar Artigo**
* **UC-06 Revisar/Aprovar (manual)**
* **UC-07 Publicar WordPress**
* **UC-08 Monitorar/Retry**

---

## 4. Apêndices

### 4.1 Matriz de Rastreabilidade (alto nível)

| Requisito | Artefato Persistido        | Status principal    |
| --------- | -------------------------- | ------------------- |
| RF-001    | submissions                | pending_scrape      |
| RF-003    | books                      | scraping_amazon → … |
| RF-005    | knowledge_base             | context_generated   |
| RF-007    | articles                   | article_generated   |
| RF-008    | articles.validation_report | ready_for_review    |
| RF-009    | articles.publish_metadata  | published           |

### 4.2 Itens a Confirmar (Checklist de reconstrução)

* Estrutura real de collections e campos (Mongo).
* Modelos Pydantic e enums de status.
* Implementação real do `ArticleStructurer` (se existe) e regras exatas.
* Conversão Markdown → HTML e campos exigidos pelo WordPress.
* Autenticação/segurança da API e dashboard.
* Estratégia de idempotência e versionamento de prompts.

---

## 5. Anexo — Estrutura de Pastas Recomendada (padrão de projeto)

```
pigmeu/
├── src/
│   ├── api/
│   ├── workers/
│   ├── scrapers/
│   ├── db/
│   ├── models/
│   ├── config.py
│   └── app.py
├── scripts/
├── static/
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---