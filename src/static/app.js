const state = {
  selectedTaskId: null,
  credentialEditingId: null,
  promptEditingId: null,
  promptExpanded: new Set(),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatDateTime(value) {
  if (!value) return "n/a";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "n/a";
  return date.toLocaleString();
}

function isValidUrl(value) {
  try {
    const parsed = new URL(value);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch (_err) {
    return false;
  }
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      detail = body.detail || JSON.stringify(body);
    } catch (_err) {}
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

function toast(message, isError = false) {
  const el = document.getElementById("toast");
  el.classList.remove("hidden");
  el.textContent = message;
  el.style.background = isError ? "#b63b3b" : "#1f2937";
  setTimeout(() => el.classList.add("hidden"), 3200);
}

function setActiveNav(target) {
  document.querySelectorAll(".nav-item").forEach((item) => item.classList.remove("is-active"));
  if (target) target.classList.add("is-active");
}

function switchSection(sectionId) {
  for (const section of document.querySelectorAll(".section")) {
    section.classList.toggle("hidden", section.id !== sectionId);
  }
}

function clearTaskErrors() {
  document.querySelectorAll("[data-field-error]").forEach((el) => {
    el.textContent = "";
  });
  ["title", "author_name", "amazon_url", "schedule_execution"].forEach((id) => {
    const input = document.getElementById(id);
    if (input) input.classList.remove("input-error");
  });
  document.querySelectorAll(".other-link-input").forEach((input) => input.classList.remove("input-error"));
}

function setTaskError(field, message) {
  const err = document.querySelector(`[data-field-error='${field}']`);
  if (err) err.textContent = message;
}

function markTaskInputError(fieldId, enabled = true) {
  const input = document.getElementById(fieldId);
  if (!input) return;
  input.classList.toggle("input-error", enabled);
}

function refreshOtherLinkButtons() {
  const rows = [...document.querySelectorAll(".link-row")];
  rows.forEach((row, idx) => {
    const btn = row.querySelector(".link-action-btn");
    if (!btn) return;
    if (idx === rows.length - 1) {
      btn.dataset.action = "add";
      btn.textContent = "+";
      btn.classList.remove("danger-btn");
      btn.classList.add("icon-btn");
    } else {
      btn.dataset.action = "remove";
      btn.textContent = "-";
      btn.classList.add("danger-btn");
      btn.classList.remove("icon-btn");
    }
  });
}

function addOtherLinkInput(value = "") {
  const root = document.getElementById("other-links");
  const row = document.createElement("div");
  row.className = "link-row";
  row.innerHTML = `
    <input type="url" class="other-link-input" placeholder="Link to complementary content about book or author" value="${escapeHtml(value)}" />
    <button type="button" class="link-action-btn icon-btn" data-action="add">+</button>
  `;
  row.querySelector(".link-action-btn").addEventListener("click", () => {
    const action = row.querySelector(".link-action-btn")?.dataset?.action;
    if (action === "add") {
      addOtherLinkInput("");
    } else {
      row.remove();
      if (!document.querySelector(".link-row")) addOtherLinkInput("");
      refreshOtherLinkButtons();
    }
  });
  root.appendChild(row);
  refreshOtherLinkButtons();
}

function collectTaskPayload() {
  const runImmediately = document.getElementById("run_immediately").checked;
  const scheduleInput = document.getElementById("schedule_execution").value;
  const otherLinks = [...document.querySelectorAll(".other-link-input")]
    .map((i) => i.value.trim())
    .filter(Boolean);

  const scheduleExecution = runImmediately || !scheduleInput ? null : new Date(scheduleInput).toISOString();
  return {
    title: document.getElementById("title").value.trim(),
    author_name: document.getElementById("author_name").value.trim(),
    amazon_url: document.getElementById("amazon_url").value.trim(),
    goodreads_url: null,
    author_site: null,
    other_links: otherLinks,
    textual_information: document.getElementById("textual_information").value.trim() || null,
    run_immediately: runImmediately,
    schedule_execution: scheduleExecution,
    main_category: document.getElementById("main_category").value || null,
    article_status: document.getElementById("article_status").value,
    user_approval_required: document.getElementById("user_approval_required").checked,
  };
}

function validateTaskPayload(payload) {
  clearTaskErrors();
  let valid = true;

  if (!payload.title) {
    setTaskError("title", "Book Title is required.");
    markTaskInputError("title");
    valid = false;
  }

  if (!payload.author_name) {
    setTaskError("author_name", "Author name is required.");
    markTaskInputError("author_name");
    valid = false;
  }

  if (!payload.amazon_url) {
    setTaskError("amazon_url", "Amazon Link is required.");
    markTaskInputError("amazon_url");
    valid = false;
  } else if (!isValidUrl(payload.amazon_url)) {
    setTaskError("amazon_url", "Amazon Link must be a valid URL.");
    markTaskInputError("amazon_url");
    valid = false;
  }

  if (!payload.run_immediately && !payload.schedule_execution) {
    setTaskError("schedule_execution", "Schedule execution is required.");
    markTaskInputError("schedule_execution");
    valid = false;
  }

  const invalidOtherLink = payload.other_links.find((link) => !isValidUrl(link));
  if (invalidOtherLink) {
    setTaskError("other_links", "Additional content links must be valid URLs.");
    document.querySelectorAll(".other-link-input").forEach((input) => {
      if (input.value.trim() && !isValidUrl(input.value.trim())) input.classList.add("input-error");
    });
    valid = false;
  }

  return valid;
}

function resetTaskForm() {
  document.getElementById("task-form").reset();
  document.getElementById("run_immediately").checked = true;
  document.getElementById("schedule_execution").disabled = true;
  document.getElementById("schedule_execution").value = "";
  document.getElementById("article_status").value = "draft";
  clearTaskErrors();
  document.getElementById("other-links").innerHTML = "";
  addOtherLinkInput("");
}

function slugifyStatus(value) {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s_-]/g, "")
    .replace(/[\s_-]+/g, "_");
}

function addCustomArticleStatus() {
  const label = window.prompt("New article status label:");
  if (!label) return;
  const slug = slugifyStatus(label);
  if (!slug) return;

  const select = document.getElementById("article_status");
  const exists = [...select.options].some((opt) => opt.value === slug);
  if (!exists) {
    const option = document.createElement("option");
    option.value = slug;
    option.textContent = label;
    select.appendChild(option);
  }
  select.value = slug;
}

async function createTask(evt) {
  evt.preventDefault();
  const payload = collectTaskPayload();
  if (!validateTaskPayload(payload)) return;

  const button = document.getElementById("create-task-btn");
  const original = button.textContent;
  button.disabled = true;
  button.textContent = "Creating...";

  try {
    const data = await api("/submit", { method: "POST", body: JSON.stringify(payload) });
    const submissionId = data.submission_id || data.id || "n/a";
    toast(`Task created: ${submissionId}`);
    resetTaskForm();
    await loadTasks();
  } catch (err) {
    const message = String(err.message || "");
    if (message.toLowerCase().includes("amazon_url")) {
      setTaskError("amazon_url", message);
      markTaskInputError("amazon_url");
    }
    toast(`Failed to create task: ${message}`, true);
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

function renderTaskActions(task) {
  const reviewActions =
    task.status === "ready_for_review"
      ? `
      <button class="ghost-btn" data-op="approve" data-id="${task.id}">Approve</button>
      <button class="ghost-btn" data-op="reject" data-id="${task.id}">Reject</button>
    `
      : "";

  const canPublish = ["approved", "ready_for_review", "published"].includes(task.status);
  const publishBtn = canPublish
    ? `<button class="primary-btn" data-op="publish" data-id="${task.id}">Publish</button>`
    : `<button class="primary-btn" data-op="publish" data-id="${task.id}" disabled>Publish</button>`;

  return `
    <div class="actions">
      <button class="ghost-btn" data-op="detail" data-id="${task.id}">Detail</button>
      <button class="ghost-btn" data-op="context" data-id="${task.id}">Context</button>
      <button class="ghost-btn" data-op="article" data-id="${task.id}">Article</button>
      ${reviewActions}
      <button class="ghost-btn" data-op="retry" data-id="${task.id}">Retry</button>
      ${publishBtn}
      <button class="danger-btn" data-op="delete" data-id="${task.id}">Delete</button>
    </div>
  `;
}

async function loadTasks() {
  const q = document.getElementById("tasks-search").value.trim();
  const status = document.getElementById("tasks-status-filter").value;
  const params = new URLSearchParams({ skip: "0", limit: "30" });
  if (q) params.set("q", q);
  if (status) params.set("status", status);

  const tableBody = document.getElementById("tasks-table-body");
  tableBody.innerHTML = `<tr><td colspan="5">Loading...</td></tr>`;
  try {
    const data = await api(`/tasks?${params.toString()}`);
    if (!data.items.length) {
      tableBody.innerHTML = `<tr><td colspan="5">No tasks found.</td></tr>`;
      return;
    }
    tableBody.innerHTML = data.items
      .map(
        (task) => `
          <tr>
            <td>${escapeHtml(task.title)}</td>
            <td>${escapeHtml(task.author_name)}</td>
            <td>${escapeHtml(task.status)}</td>
            <td>${formatDateTime(task.created_at)}</td>
            <td>${renderTaskActions(task)}</td>
          </tr>
        `
      )
      .join("");
  } catch (err) {
    tableBody.innerHTML = `<tr><td colspan="5">Failed: ${escapeHtml(err.message)}</td></tr>`;
  }
}

async function loadTaskDetail(taskId) {
  state.selectedTaskId = taskId;
  const output = document.getElementById("task-detail-output");
  output.textContent = "Loading...";
  try {
    const detail = await api(`/tasks/${taskId}`);
    output.textContent = JSON.stringify(detail, null, 2);
  } catch (err) {
    output.textContent = `Failed: ${err.message}`;
  }
}

async function executeTaskAction(action, taskId) {
  try {
    if (action === "detail") {
      await loadTaskDetail(taskId);
      return;
    }
    if (action === "context") {
      await api(`/tasks/${taskId}/generate_context`, { method: "POST" });
      toast("Context generation enqueued");
    } else if (action === "article") {
      await api(`/tasks/${taskId}/generate_article`, { method: "POST" });
      toast("Article generation enqueued");
    } else if (action === "approve") {
      await api(`/tasks/${taskId}/approve`, { method: "POST" });
      toast("Task approved");
    } else if (action === "reject") {
      await api(`/tasks/${taskId}/reject`, { method: "POST" });
      toast("Task rejected");
    } else if (action === "retry") {
      await api(`/tasks/${taskId}/retry`, { method: "POST", body: JSON.stringify({}) });
      toast("Retry enqueued");
    } else if (action === "publish") {
      await api(`/tasks/${taskId}/publish_article`, { method: "POST" });
      toast("Publishing enqueued");
    } else if (action === "delete") {
      await api(`/tasks/${taskId}`, { method: "DELETE" });
      toast("Task deleted");
    }
    await loadTasks();
    if (state.selectedTaskId === taskId) {
      await loadTaskDetail(taskId);
    }
  } catch (err) {
    toast(`Action failed: ${err.message}`, true);
  }
}

function serviceLabel(service) {
  const labels = {
    openai: "OpenAI API",
    mistral: "Mistral Cloud API",
    groq: "Groq API",
    wordpress: "WordPress API",
    custom: "Custom",
  };
  return labels[service] || service;
}

function credentialPayloadFromForm() {
  return {
    service: document.getElementById("credential_service").value,
    name: document.getElementById("credential_name").value.trim(),
    secret: document.getElementById("credential_secret").value.trim(),
    username_email: document.getElementById("credential_username").value.trim() || null,
    active: document.getElementById("credential_active").checked,
  };
}

function openCredentialModal(item = null) {
  state.credentialEditingId = item?.id || null;
  document.getElementById("credential-modal-title").textContent = state.credentialEditingId
    ? "Edit credential"
    : "Add new credential";

  document.getElementById("credential_id").value = item?.id || "";
  document.getElementById("credential_service").value = item?.service || "openai";
  document.getElementById("credential_name").value = item?.name || "";
  document.getElementById("credential_secret").value = "";
  document.getElementById("credential_secret").required = true;
  document.getElementById("credential_username").value = item?.username_email || "";
  document.getElementById("credential_active").checked = item?.active ?? true;

  document.getElementById("credential-modal").showModal();
}

async function loadCredentials() {
  const root = document.getElementById("credentials-list");
  root.innerHTML = "<div class='empty-state'>Loading...</div>";
  try {
    const data = await api("/credentials?skip=0&limit=100");
    if (!data.items.length) {
      root.innerHTML = "<div class='empty-state'>No credentials available.</div>";
      return;
    }

    root.innerHTML = data.items
      .map(
        (item) => `
          <article class="credential-card">
            <div class="credential-head">
              <div>
                <h3 class="credential-title">${escapeHtml(item.name)}</h3>
                <p class="credential-meta"><em>Account type: ${escapeHtml(serviceLabel(item.service))}</em></p>
                <p class="credential-meta">Created: ${formatDateTime(item.created_at)} &nbsp;&nbsp; Last used: ${formatDateTime(
                  item.last_used_at
                )}</p>
              </div>
              <div class="card-actions">
                <span class="badge ${item.active ? "active" : "inactive"}">${item.active ? "Active" : "Inactive"}</span>
                <button class="ghost-btn" data-cred-op="edit" data-id="${item.id}">Edit</button>
                <button class="danger-btn" data-cred-op="delete" data-id="${item.id}">Delete</button>
              </div>
            </div>
          </article>
        `
      )
      .join("");
  } catch (err) {
    root.innerHTML = `<div class="empty-state">Failed: ${escapeHtml(err.message)}</div>`;
  }
}

async function credentialAction(op, id) {
  try {
    if (op === "edit") {
      const item = await api(`/credentials/${id}`);
      openCredentialModal(item);
      return;
    }
    if (op === "delete") {
      await api(`/credentials/${id}`, { method: "DELETE" });
      toast("Credential deleted");
    }
    await loadCredentials();
  } catch (err) {
    toast(`Credential action failed: ${err.message}`, true);
  }
}

async function saveCredential(evt) {
  evt.preventDefault();
  const payload = credentialPayloadFromForm();
  if (!payload.secret) {
    toast("API Key is required.", true);
    return;
  }

  const submitBtn = evt.submitter;
  if (submitBtn) submitBtn.disabled = true;
  try {
    if (state.credentialEditingId) {
      await api(`/credentials/${state.credentialEditingId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
    } else {
      await api("/credentials", { method: "POST", body: JSON.stringify(payload) });
    }
    document.getElementById("credential-modal").close();
    toast("Credential saved");
    await loadCredentials();
  } catch (err) {
    toast(`Failed to save credential: ${err.message}`, true);
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

function promptPayloadFromForm() {
  return {
    name: document.getElementById("prompt_name").value.trim(),
    purpose: document.getElementById("prompt_purpose").value.trim() || "article",
    short_description: document.getElementById("prompt_short_description").value.trim() || null,
    system_prompt: document.getElementById("prompt_system_prompt").value.trim(),
    user_prompt: document.getElementById("prompt_user_prompt").value.trim(),
    active: true,
  };
}

function openPromptModal(item = null) {
  state.promptEditingId = item?.id || null;
  document.getElementById("prompt-modal-title").textContent = state.promptEditingId ? "Add/Edit Prompt" : "Add/Edit Prompt";
  document.getElementById("prompt_id").value = item?.id || "";
  document.getElementById("prompt_name").value = item?.name || "";
  document.getElementById("prompt_purpose").value = item?.purpose || "article";
  document.getElementById("prompt_short_description").value = item?.short_description || "";
  document.getElementById("prompt_system_prompt").value = item?.system_prompt || "";
  document.getElementById("prompt_user_prompt").value = item?.user_prompt || "";
  document.getElementById("prompt-modal").showModal();
}

function togglePromptExpanded(promptId) {
  if (state.promptExpanded.has(promptId)) {
    state.promptExpanded.delete(promptId);
  } else {
    state.promptExpanded.add(promptId);
  }
}

function promptCardTemplate(item) {
  const expanded = state.promptExpanded.has(item.id);
  const shortDescription = escapeHtml(item.short_description || "Prompt short description");
  return `
    <article class="prompt-card ${expanded ? "expanded" : ""}">
      <div class="prompt-head">
        <div>
          <h3 class="prompt-title">${escapeHtml(item.name)}</h3>
          <p class="prompt-meta"><em>${shortDescription}</em></p>
          <p class="prompt-meta">${shortDescription}</p>
        </div>
        <div class="card-actions">
          <span class="badge ${item.active ? "active" : "inactive"}">${item.active ? "Active" : "Inactive"}</span>
          <button class="ghost-btn" data-prompt-op="edit" data-id="${item.id}">Edit</button>
          <button class="danger-btn" data-prompt-op="delete" data-id="${item.id}">Delete</button>
          <button class="ghost-btn" data-prompt-op="toggle" data-id="${item.id}">${expanded ? "Collapse" : "Expand"}</button>
        </div>
      </div>
      <div class="prompt-details">
        <p class="prompt-label">System prompt</p>
        <p>${escapeHtml(item.system_prompt || "").replaceAll("\n", "<br />")}</p>
        <p class="prompt-label">User Prompt</p>
        <p>${escapeHtml(item.user_prompt || "").replaceAll("\n", "<br />")}</p>
      </div>
    </article>
  `;
}

async function loadPrompts() {
  const root = document.getElementById("prompts-list");
  root.innerHTML = "<div class='empty-state'>Loading...</div>";
  try {
    const data = await api("/prompts?skip=0&limit=100");
    if (!data.items.length) {
      root.innerHTML = "<div class='empty-state'>No prompts available.</div>";
      return;
    }
    root.innerHTML = data.items.map(promptCardTemplate).join("");
  } catch (err) {
    root.innerHTML = `<div class="empty-state">Failed: ${escapeHtml(err.message)}</div>`;
  }
}

async function promptAction(op, id) {
  try {
    if (op === "edit") {
      const item = await api(`/prompts/${id}`);
      openPromptModal(item);
      return;
    }
    if (op === "delete") {
      await api(`/prompts/${id}`, { method: "DELETE" });
      state.promptExpanded.delete(id);
      toast("Prompt deleted");
      await loadPrompts();
      return;
    }
    if (op === "toggle") {
      togglePromptExpanded(id);
      await loadPrompts();
    }
  } catch (err) {
    toast(`Prompt action failed: ${err.message}`, true);
  }
}

async function savePrompt(evt) {
  evt.preventDefault();
  const payload = promptPayloadFromForm();
  if (!payload.name || !payload.system_prompt || !payload.user_prompt) {
    toast("Prompt name, system prompt and user prompt are required.", true);
    return;
  }

  const submitBtn = evt.submitter;
  if (submitBtn) submitBtn.disabled = true;
  try {
    if (state.promptEditingId) {
      await api(`/prompts/${state.promptEditingId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
    } else {
      await api("/prompts", { method: "POST", body: JSON.stringify(payload) });
    }
    document.getElementById("prompt-modal").close();
    toast("Prompt saved");
    await loadPrompts();
  } catch (err) {
    toast(`Failed to save prompt: ${err.message}`, true);
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
}

function bindGlobalEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const section = btn.dataset.section;
      if (!section) {
        toast("Module not implemented in this web view.");
        return;
      }
      setActiveNav(btn);
      switchSection(section);
      if (section === "tasks-section") await loadTasks();
      if (section === "credentials-section") await loadCredentials();
      if (section === "prompts-section") await loadPrompts();
    });
  });

  document.getElementById("create-task-btn").addEventListener("click", createTask);
  document.getElementById("run_immediately").addEventListener("change", (evt) => {
    const schedule = document.getElementById("schedule_execution");
    schedule.disabled = evt.target.checked;
    if (evt.target.checked) {
      schedule.value = "";
      markTaskInputError("schedule_execution", false);
      setTaskError("schedule_execution", "");
    }
  });
  document.getElementById("add-article-status-btn").addEventListener("click", addCustomArticleStatus);

  document.getElementById("refresh-tasks-btn").addEventListener("click", loadTasks);
  document.getElementById("tasks-search").addEventListener("change", loadTasks);
  document.getElementById("tasks-status-filter").addEventListener("change", loadTasks);

  document.getElementById("tasks-table-body").addEventListener("click", (evt) => {
    const target = evt.target;
    const op = target?.dataset?.op;
    const id = target?.dataset?.id;
    if (op && id && !target.disabled) executeTaskAction(op, id);
  });

  document.getElementById("open-credential-modal-btn").addEventListener("click", () => openCredentialModal());
  document.getElementById("credential-form").addEventListener("submit", saveCredential);
  document.getElementById("credentials-list").addEventListener("click", (evt) => {
    const target = evt.target;
    const op = target?.dataset?.credOp;
    const id = target?.dataset?.id;
    if (op && id) credentialAction(op, id);
  });

  document.getElementById("open-prompt-modal-btn").addEventListener("click", () => openPromptModal());
  document.getElementById("prompt-form").addEventListener("submit", savePrompt);
  document.getElementById("prompts-list").addEventListener("click", (evt) => {
    const target = evt.target;
    const op = target?.dataset?.promptOp;
    const id = target?.dataset?.id;
    if (op && id) promptAction(op, id);
  });

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const modalId = btn.dataset.close;
      document.getElementById(modalId).close();
    });
  });
}

async function init() {
  bindGlobalEvents();
  addOtherLinkInput("");
  await loadTasks();
}

init();
