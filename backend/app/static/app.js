// Interfata web: vorbeste cu API-ul prin fetch() si actualizeaza pagina.

const $ = (id) => document.getElementById(id);

// ---------- Utilitare ----------

// Creeaza un element HTML. Textul se pune cu textContent (sigur: nu interpreteaza HTML).
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showStatus(message, isError = false) {
  const box = $("status");
  box.hidden = !message;
  box.textContent = message || "";
  box.classList.toggle("error", isError);
}

// Apel la API: intoarce JSON-ul sau arunca eroarea cu mesajul primit de la server.
async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join("; ") : data.detail;
    throw new Error(detail || `Eroare ${response.status}`);
  }
  return data;
}

// ---------- Documente ----------

async function loadDocuments() {
  const docs = await api("/documents");
  const list = $("doc-list");
  list.replaceChildren();

  if (docs.length === 0) {
    list.append(el("li", "meta", "Niciun document încă."));
    return;
  }

  for (const doc of docs) {
    const li = el("li");
    const info = el("div", "info");
    info.append(el("div", "name", doc.title || doc.source));
    info.title = doc.source;
    info.append(el("div", "meta", `${doc.chunks} fragmente · ${new Date(doc.created_at).toLocaleString("ro-RO")}`));

    const del = el("button", "delete", "×");
    del.title = "Șterge documentul";
    del.onclick = async () => {
      if (!confirm(`Ștergi „${doc.title || doc.source}”?`)) return;
      await api(`/documents/${doc.id}`, { method: "DELETE" });
      loadDocuments();
    };

    li.append(el("span", "badge", doc.source_type), info, del);
    list.append(li);
  }
}

async function uploadFiles(files) {
  for (const [i, file] of [...files].entries()) {
    showStatus(`Procesez ${file.name} (${i + 1}/${files.length})... poate dura câteva minute.`);
    const form = new FormData();
    form.append("file", file);
    try {
      const r = await api("/documents/file", { method: "POST", body: form });
      showStatus(`✓ ${r.source}: ${r.chunks} fragmente în ${r.seconds.toFixed(1)}s`);
    } catch (e) {
      showStatus(`✗ ${file.name}: ${e.message}`, true);
    }
    await loadDocuments();
  }
}

async function addUrl(event) {
  event.preventDefault();
  const input = $("url-input");
  const button = event.submitter;
  button.disabled = true;
  showStatus("Descarc și procesez pagina... poate dura câteva minute.");
  try {
    const r = await api("/documents/url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: input.value }),
    });
    showStatus(`✓ ${r.title}: ${r.chunks} fragmente în ${r.seconds.toFixed(1)}s`);
    input.value = "";
  } catch (e) {
    showStatus(`✗ ${e.message}`, true);
  }
  button.disabled = false;
  loadDocuments();
}

// ---------- Chat ----------

function addMessage(role, text) {
  const messages = $("messages");
  messages.querySelector(".hint")?.remove();
  const msg = el("div", `msg ${role}`, text);
  messages.append(msg);
  messages.scrollTop = messages.scrollHeight;
  return msg;
}

function renderSources(sources) {
  const details = el("details", "sources");
  details.append(el("summary", null, `Surse (${sources.length})`));
  sources.forEach((s, i) => {
    const box = el("div", "source");
    box.append(el("div", "head", `[${i + 1}] ${s.source} · fragment ${s.chunk_index} · similaritate ${s.similarity.toFixed(2)}`));
    box.append(el("div", "text", s.content));
    details.append(box);
  });
  return details;
}

async function ask(event) {
  event.preventDefault();
  const input = $("question");
  const button = event.submitter;
  const question = input.value.trim();

  addMessage("user", question);
  input.value = "";
  button.disabled = true;
  const pending = addMessage("bot loading", "Caut în documente și formulez răspunsul...");
  const started = performance.now();

  try {
    const r = await api("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, k: 4 }),
    });
    pending.classList.remove("loading");
    pending.textContent = r.answer;
    pending.append(el("div", "meta", `(${((performance.now() - started) / 1000).toFixed(1)}s)`));
    if (r.sources.length) pending.append(renderSources(r.sources));
  } catch (e) {
    pending.classList.remove("loading");
    pending.textContent = `Eroare: ${e.message}`;
  }
  button.disabled = false;
  input.focus();
}

// ---------- Drag & drop ----------

const dropzone = $("dropzone");
["dragenter", "dragover"].forEach((type) =>
  dropzone.addEventListener(type, (e) => { e.preventDefault(); dropzone.classList.add("over"); }));
["dragleave", "drop"].forEach((type) =>
  dropzone.addEventListener(type, (e) => { e.preventDefault(); dropzone.classList.remove("over"); }));
dropzone.addEventListener("drop", (e) => uploadFiles(e.dataTransfer.files));
$("file-input").addEventListener("change", (e) => { uploadFiles(e.target.files); e.target.value = ""; });

// ---------- Pornire ----------

$("url-form").addEventListener("submit", addUrl);
$("ask-form").addEventListener("submit", ask);
loadDocuments().catch((e) => showStatus(`Nu pot contacta API-ul: ${e.message}`, true));
