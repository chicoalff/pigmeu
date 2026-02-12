# SRS — Software Requirements Specification (IEEE) com Numeração Rígida

**Projeto:** PIGMEU
**Versão:** 1.0 (reconstruída)
**Data:** 2026-02-12
**Autor:** Chico Alff

> Itens marcados como **[ASSUNÇÃO]** dependem de validação no repositório/infra reconstruída.

---

## 1. Introdução

### 1.1 Propósito

Este documento especifica os requisitos do sistema **PIGMEU**, um pipeline automatizado de produção editorial a partir de fontes externas (ex.: Amazon/Goodreads), com geração de contexto e artigo SEO via LLM e publicação opcional em WordPress.

### 1.2 Escopo

O PIGMEU deve:

* Ingerir submissões de livros.
* Executar scraping e enriquecimento.
* Gerar contexto estruturado (Markdown).
* Gerar artigo SEO (Markdown/HTML) com regras editoriais.
* Validar estrutura editorial do artigo.
* Permitir operação via API e dashboard.
* Publicar em WordPress (opcional).
* Permitir retry e acompanhamento do pipeline.

### 1.3 Definições, Acrônimos e Abreviações

* **LLM**: Large Language Model.
* **Submission**: solicitação (job) para processar um livro.
* **KB (Knowledge Base)**: contexto estruturado gerado.
* **SEO**: Search Engine Optimization.
* **H1/H2/H3**: headings.
* **Idempotência**: reprocessar sem duplicações inconsistentes.
* **Worker/Task**: processamento assíncrono via Celery.

### 1.4 Referências

* IEEE 830 (SRS) e princípios de engenharia de requisitos ISO/IEC/IEEE 29148.

### 1.5 Visão Geral do Documento

* Seção 2: descrição geral do produto.
* Seção 3: requisitos específicos (interfaces, funções, restrições, RNF).
* Seção 4: apêndices (rastreabilidade, validações, itens pendentes).

---

## 2. Descrição Geral

### 2.1 Perspectiva do Produto

O PIGMEU é um sistema distribuído composto por:

* API REST (FastAPI) para controle e consultas.
* Workers assíncronos (Celery) para scraping e geração.
* MongoDB para persistência.
* Redis para fila/broker.
* Integrações externas (OpenAI, WordPress, web scraping).

### 2.2 Funções do Produto

* Ingestão de livros (submissões).
* Scraping Amazon e enriquecimento Goodreads.
* Geração de contexto estruturado.
* Geração de artigo SEO.
* Validação editorial do artigo.
* Operação via dashboard e endpoints.
* Publicação WordPress (opcional).
* Retry e métricas (parcial/planejado).

### 2.3 Classes de Usuário e Características

* **Operador/Editor**: dispara pipeline, revisa e publica.
* **Administrador Técnico**: configura prompts, credenciais e infraestrutura.
* **Integração/Agente**: utiliza API para automação.

### 2.4 Ambiente Operacional

* Linux/container.
* MongoDB, Redis, API, Workers.
* Integrações via HTTP(s) com OpenAI/WordPress e fontes web.

### 2.5 Restrições de Design e Implementação

* Pipeline assíncrono com tasks encadeadas.
* Prompts armazenados e versionados como dados.
* Regras editoriais obrigatórias no artigo final.
* Scraping sujeito a bloqueios e rate limit.
* Resiliência: retries + fallback em ausência de credenciais LLM.

### 2.6 Documentação do Usuário

* **[ASSUNÇÃO]** README e guia de operação (API/infra).
* **[ASSUNÇÃO]** instruções de seeds de prompts e credenciais.

### 2.7 Suposições e Dependências

* Estabilidade do scraping depende de alterações nos sites.
* Disponibilidade do provedor LLM (OpenAI).
* Permissões e credenciais válidas no WordPress.
* Conectividade e latência externa variáveis.

---

## 3. Requisitos Específicos

### 3.1 Requisitos de Interfaces Externas

#### 3.1.1 Interface do Usuário (UI)

3.1.1.1 O sistema deve prover um dashboard web para listar submissões com paginação e filtros por status.
3.1.1.2 O dashboard deve permitir visualizar detalhes de uma submissão (status, timestamps, erros e links para artefatos).
3.1.1.3 O dashboard deve permitir acionar manualmente geração de contexto e geração de artigo.
3.1.1.4 O dashboard deve permitir reprocessar (retry) etapas com falha.
3.1.1.5 **[ASSUNÇÃO]** O dashboard deve permitir publicar em WordPress quando habilitado.

#### 3.1.2 Interface de Hardware

3.1.2.1 Não aplicável.

#### 3.1.3 Interfaces de Software

3.1.3.1 O sistema deve persistir dados em MongoDB.
3.1.3.2 O sistema deve utilizar Redis como broker para Celery.
3.1.3.3 O sistema deve integrar com OpenAI API para geração de texto.
3.1.3.4 **[ASSUNÇÃO]** O sistema deve integrar com WordPress REST API para publicação.
3.1.3.5 O sistema deve executar scraping via HTTP(s) nas fontes suportadas.

#### 3.1.4 Interfaces de Comunicação

3.1.4.1 A API deve expor endpoints REST/JSON.
3.1.4.2 Os workers devem consumir e publicar mensagens via Redis/Celery.
3.1.4.3 As integrações externas devem ocorrer via HTTP(s).

---

### 3.2 Requisitos Funcionais

> Para manter numeração rígida, cada requisito é um item atômico.

#### 3.2.1 Ingestão de Submissões

3.2.1.1 O sistema deve permitir criar uma submissão a partir de uma URL de livro (ex.: Amazon).
3.2.1.2 Ao criar a submissão, o sistema deve persistir um registro em `submissions`.
3.2.1.3 Ao criar a submissão, o sistema deve atribuir status inicial `pending_scrape`.
3.2.1.4 Ao criar a submissão, o sistema deve retornar um identificador único `submission_id`.

#### 3.2.2 Orquestração do Pipeline

3.2.2.1 O sistema deve iniciar automaticamente o pipeline de scraping após a submissão (modo automático) **[ASSUNÇÃO]**.
3.2.2.2 O sistema deve suportar iniciar o pipeline manualmente via endpoint (modo manual) **[ASSUNÇÃO]**.
3.2.2.3 O sistema deve executar scraping Amazon antes do scraping Goodreads.
3.2.2.4 O sistema deve registrar o status de execução de cada etapa do pipeline em `submissions`.

#### 3.2.3 Scraping Amazon

3.2.3.1 O sistema deve extrair metadados do livro a partir da página da Amazon.
3.2.3.2 O sistema deve persistir os metadados extraídos na collection `books`.
3.2.3.3 O sistema deve vincular o registro de `books` à `submission_id`.
3.2.3.4 Em falha no scraping Amazon, o sistema deve atualizar o status para `scraping_failed`.
3.2.3.5 Em falha no scraping Amazon, o sistema deve persistir diagnóstico do erro (mensagem e etapa).

#### 3.2.4 Enriquecimento Goodreads

3.2.4.1 O sistema deve tentar enriquecer o livro com dados do Goodreads.
3.2.4.2 O sistema deve persistir os dados do Goodreads no registro correspondente em `books`.
3.2.4.3 Em falha no scraping Goodreads, o sistema deve registrar o erro sem bloquear o pipeline para geração de contexto.

#### 3.2.5 Geração de Contexto (Knowledge Base)

3.2.5.1 O sistema deve gerar um contexto estruturado em Markdown para o livro.
3.2.5.2 O sistema deve selecionar o prompt de contexto a partir do repositório de prompts (ex.: `purpose` contendo “context”).
3.2.5.3 O sistema deve utilizar credenciais do provedor LLM armazenadas em `credentials`.
3.2.5.4 O sistema deve persistir o contexto gerado na collection `knowledge_base`.
3.2.5.5 O sistema deve vincular o contexto à `submission_id` e/ou `book_id`.
3.2.5.6 O sistema deve atualizar status para `context_generation` durante execução.
3.2.5.7 Ao finalizar com sucesso, o sistema deve atualizar status para `context_generated`.
3.2.5.8 Na ausência de credenciais LLM, o sistema deve gerar um contexto mínimo via fallback local.

#### 3.2.6 Extração de Tópicos

3.2.6.1 O sistema deve extrair tópicos principais do livro (ex.: 3 tópicos) a partir do contexto e/ou metadados.
3.2.6.2 O sistema deve persistir a estrutura de tópicos associada à submissão.
3.2.6.3 Em falha na extração de tópicos, o sistema deve prosseguir com geração de artigo usando apenas contexto.

#### 3.2.7 Geração de Artigo SEO

3.2.7.1 O sistema deve gerar um artigo SEO a partir de `title`, `author` e `knowledge_base`.
3.2.7.2 O sistema deve selecionar o prompt de artigo a partir do repositório de prompts (ex.: `purpose` contendo “article”).
3.2.7.3 O sistema deve persistir o artigo gerado na collection `articles`.
3.2.7.4 O sistema deve atualizar status para `pending_article` antes da execução **[ASSUNÇÃO]**.
3.2.7.5 Ao finalizar com sucesso, o sistema deve atualizar status para `article_generated`.
3.2.7.6 Na ausência de credenciais LLM, o sistema deve gerar um artigo mínimo via fallback local.

#### 3.2.8 Validação Estrutural do Artigo

3.2.8.1 O sistema deve validar que o artigo contém exatamente 1 H1.
3.2.8.2 O sistema deve validar que o artigo contém 8 seções H2.
3.2.8.3 O sistema deve validar que pelo menos um H2 contém de 2 a 4 H3.
3.2.8.4 O sistema deve validar que o artigo possui entre 800 e 1333 palavras.
3.2.8.5 O sistema deve gerar um relatório de validação com métricas e violações encontradas.
3.2.8.6 Em caso de validação bem-sucedida, o sistema deve atualizar status para `ready_for_review`.
3.2.8.7 Em caso de falha de validação, o sistema deve manter o artigo persistido e marcar o resultado como inválido (status ou flag).

#### 3.2.9 Busca e Sumarização de Links Externos **[ASSUNÇÃO: planejado]**

3.2.9.1 O sistema deve localizar links externos relevantes ao tema do artigo.
3.2.9.2 O sistema deve sumarizar cada link encontrado em formato estruturado.
3.2.9.3 O sistema deve persistir resumos na collection `summaries`.
3.2.9.4 Em falha de sumarização de links, o sistema não deve bloquear o pipeline principal.

#### 3.2.10 Publicação no WordPress **[ASSUNÇÃO: planejado/parcial]**

3.2.10.1 O sistema deve converter o conteúdo do artigo de Markdown para HTML.
3.2.10.2 O sistema deve publicar o artigo via WordPress REST API.
3.2.10.3 O sistema deve persistir `wordpress_post_id` e `wordpress_url` no registro do artigo.
3.2.10.4 Ao finalizar com sucesso, o sistema deve atualizar status para `published`.
3.2.10.5 O sistema deve impedir publicação de artigos inválidos (não aprovados) **[ASSUNÇÃO]**.

#### 3.2.11 Consulta e Operação via API

3.2.11.1 O sistema deve expor endpoint para listar submissões com paginação.
3.2.11.2 O sistema deve expor endpoint para filtrar submissões por status.
3.2.11.3 O sistema deve expor endpoint para obter detalhes de uma submissão por id.
3.2.11.4 O sistema deve expor endpoint para atualizar campos permitidos de uma submissão (PATCH).
3.2.11.5 O sistema deve expor endpoint para acionar geração de contexto para uma submissão.
3.2.11.6 O sistema deve expor endpoint para acionar geração de artigo para uma submissão.

#### 3.2.12 Retry / Reprocessamento

3.2.12.1 O sistema deve permitir reprocessar scraping Amazon mediante solicitação.
3.2.12.2 O sistema deve permitir reprocessar geração de contexto mediante solicitação.
3.2.12.3 O sistema deve permitir reprocessar geração de artigo mediante solicitação.
3.2.12.4 **[ASSUNÇÃO]** O sistema deve permitir reprocessar publicação WordPress mediante solicitação.
3.2.12.5 O sistema deve registrar o número de tentativas por etapa e por submissão.

#### 3.2.13 Métricas **[ASSUNÇÃO: parcial/planejado]**

3.2.13.1 O sistema deve expor endpoint `/stats` com agregados por status.
3.2.13.2 O sistema deve expor taxa de sucesso por etapa (scraping, contexto, artigo, publicação).
3.2.13.3 O sistema deve expor tempos médios por etapa (start/end).

---

### 3.3 Requisitos de Desempenho

3.3.1 A API deve responder endpoints de listagem e detalhe em tempo aceitável sob carga nominal **[ASSUNÇÃO: definir SLO]**.
3.3.2 O sistema deve registrar latência de chamadas LLM por submissão **[ASSUNÇÃO]**.
3.3.3 O sistema deve suportar execução paralela de múltiplas submissões por workers configuráveis.

---

### 3.4 Restrições de Projeto

3.4.1 O sistema deve separar claramente a camada API da camada de processamento assíncrono (workers).
3.4.2 O sistema deve armazenar prompts como dados versionáveis.
3.4.3 O sistema deve persistir estados do pipeline para permitir retomada após falhas.

---

### 3.5 Atributos do Sistema (Requisitos Não Funcionais)

#### 3.5.1 Confiabilidade

3.5.1.1 O sistema deve implementar retry automático para tasks instáveis (mínimo 3 tentativas).
3.5.1.2 O sistema deve implementar backoff exponencial entre tentativas.
3.5.1.3 O sistema deve registrar falhas com etapa, mensagem e timestamp.

#### 3.5.2 Disponibilidade e Recuperação

3.5.2.1 O sistema deve permitir reinício de API e workers sem perda de rastreabilidade do pipeline.
3.5.2.2 O sistema deve permitir retomar submissões em estados intermediários após reinício **[ASSUNÇÃO]**.

#### 3.5.3 Consistência e Idempotência

3.5.3.1 O sistema deve evitar duplicação de artigos/KB ao reprocessar a mesma submissão.
3.5.3.2 O sistema deve manter referência estável entre `submission`, `book`, `knowledge_base` e `article`.

#### 3.5.4 Segurança

3.5.4.1 O sistema não deve registrar credenciais em logs.
3.5.4.2 O sistema deve armazenar credenciais de forma segura (env/secret store).
3.5.4.3 **[ASSUNÇÃO]** O sistema deve proteger endpoints sensíveis com autenticação/autorização.

#### 3.5.5 Observabilidade

3.5.5.1 O sistema deve registrar logs estruturados incluindo `submission_id`.
3.5.5.2 O sistema deve registrar timestamps de início e fim de cada etapa.
3.5.5.3 O sistema deve registrar exceções com detalhes suficientes para diagnóstico.

#### 3.5.6 Manutenibilidade

3.5.6.1 O sistema deve adotar modularização por camadas (api/workers/scrapers/db/models).
3.5.6.2 O sistema deve permitir evolução de prompts sem alteração de código (seed + versionamento).

#### 3.5.7 Portabilidade

3.5.7.1 **[ASSUNÇÃO]** O sistema deve ser executável via Docker Compose para ambientes locais e servidores.

---

### 3.6 Requisitos de Banco de Dados

3.6.1 O sistema deve persistir `submissions` com status, tentativas, timestamps e erros.
3.6.2 O sistema deve persistir `books` com metadados extraídos e enriquecidos.
3.6.3 O sistema deve persistir `knowledge_base` como Markdown estruturado.
3.6.4 O sistema deve persistir `articles` como Markdown e/ou HTML, com relatório de validação.
3.6.5 O sistema deve persistir `prompts` com `purpose`, `version` e `content`.
3.6.6 O sistema deve persistir `credentials` para integrações externas.
3.6.7 **[ASSUNÇÃO]** O sistema deve persistir `summaries` de links externos.

---

### 3.7 Estados e Transições do Pipeline

3.7.1 O sistema deve suportar os seguintes estados mínimos:

* `pending_scrape`
* `scraping_amazon`
* `scraping_goodreads`
* `context_generation`
* `context_generated`
* `pending_article`
* `article_generated`
* `ready_for_review`
* `published`
* `scraping_failed`

3.7.2 O sistema deve transitar estados conforme a execução das tasks.
3.7.3 O sistema deve registrar o motivo de falha e etapa quando entrar em estado de falha.
3.7.4 **[ASSUNÇÃO]** O sistema deve suportar estados editoriais adicionais (`approved`, `rejected`) quando houver revisão manual.

---

## 4. Apêndices

### 4.1 Matriz de Rastreabilidade (resumo)

* 3.2.3.x → `books`
* 3.2.5.x → `knowledge_base`
* 3.2.7.x e 3.2.8.x → `articles`
* 3.2.10.x → `articles.publish_metadata` + WordPress

### 4.2 Itens Pendentes de Confirmação (controle de risco)

* Campos reais de cada collection.
* Endpoints exatos implementados (rotas e payloads).
* Estratégia de autenticação do dashboard/API.
* Implementação real do validador editorial (ArticleStructurer).
* Implementação real de publicação WordPress e mapeamento de campos SEO.
* Mecanismo real de idempotência (upsert, versionamento, locks).
