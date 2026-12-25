import { $, escapeHtml, getJson } from "./commun.js";
import { projectTabs } from "./projet.js";

const SUGGESTIONS = [
  "J'ai donné mon mot de passe à un faux site, que dois-je faire ?",
  "Quelle affaire totalise le plus d'années de prison ?",
  "Comment fonctionnait OneCoin, et combien de personnes ont été condamnées ?",
  "Ce SMS est-il une arnaque ? « Votre colis est bloqué, payez 1,99 € sous 24h : http://laposte-colis.info »",
];
const MODES = { multi: "Multi-Agent", unique: "Single Agent", classique: "Classic RAG" };

/* L'historique vit dans sessionStorage : il dure le temps de la session. */
const store = {
  read: (key, fallback) => JSON.parse(sessionStorage.getItem(key)) ?? fallback,
  write: (key, value) => sessionStorage.setItem(key, JSON.stringify(value)),
};
const chats = store.read("chats", []);
let currentId = store.read("current", null);
let busy = false;
let corpus = null;
let page = "data"; // page affichée hors discussion

const current = () => chats.find((chat) => chat.id === currentId);
const save = () => {
  store.write("chats", chats);
  store.write("current", currentId);
};

/* Rosace guillochée, comme sur un billet de banque. */
function drawRosette(svg, rings) {
  svg.innerHTML = rings.map(([radius, depth, petals, phase, alt]) => {
    const points = [];
    for (let i = 0; i < 720; i++) {
      const angle = (i / 720) * Math.PI * 2;
      const r = radius + depth * Math.sin(petals * angle + phase);
      points.push(`${(r * Math.cos(angle)).toFixed(2)} ${(r * Math.sin(angle)).toFixed(2)}`);
    }
    return `<path${alt ? ' class="alt"' : ""} d="M${points.join("L")}Z"/>`;
  }).join("");
}

function drawIdentity() {
  const ring = (count, radius, depth, petals, alt) =>
    Array.from({ length: count }, (_, k) => [radius, depth, petals, (k * 2 * Math.PI) / count, alt]);
  drawRosette($("rosette"), [...ring(12, 76, 20, 12), ...ring(8, 42, 16, 8, true), ...ring(6, 17, 8, 6)]);
  drawRosette($("brand-mark"), ring(4, 66, 28, 8));
}

/* Discussion */
function renderAnswer(text) {
  const inline = (line) => escapeHtml(line)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\s*\[(\d+)\]/g, ' <button class="cite" data-rank="$1" aria-label="Voir la source $1">$1</button>');
  let html = "";
  let inList = false;
  for (const line of text.split("\n")) {
    const item = line.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)/);
    if (!line.trim()) continue;
    if (item && !inList) html += "<ul>";
    if (!item && inList) html += "</ul>";
    inList = Boolean(item);
    html += item ? `<li>${inline(item[1])}</li>` : `<p>${inline(line)}</p>`;
  }
  return html + (inList ? "</ul>" : "");
}

/* Une adresse n'est cliquable que si elle est sûre : le Web peut renvoyer n'importe quoi. */
const safeLink = (link) => (/^(https?:\/\/|\/corpus\/)/.test(link) ? link : "");
const TYPES = { document: "Document", sql: "SQL", web: "Web", analyse: "Analyse" };

function renderSources(sources) {
  if (!sources?.length) return "";
  const rows = sources.map(({ numero, type, titre, detail, contenu, lien }) => {
    const label = `<span class="cite">${numero}</span><span class="kind ${type}">${TYPES[type]}</span>
      <span class="name">${escapeHtml(titre)}</span><span class="where">${escapeHtml(type === "sql" ? "" : detail)}</span>`;
    const link = safeLink(lien);
    const open = link ? `<a href="${escapeHtml(link)}" target="_blank" rel="noopener">Ouvrir la source</a>` : "";
    const query = type === "sql" ? `<pre class="query">${escapeHtml(detail)}</pre>` : "";
    return `<li><details class="source" data-rank="${numero}"><summary>${label}</summary>
      ${query}<p>${escapeHtml(contenu)}</p>${open}</details></li>`;
  });
  return `<div class="sources"><h3>Sources</h3><ol>${rows.join("")}</ol></div>`;
}

/* Traçabilité : qui a fait quoi, dans l'ordre. */
function renderSteps({ etapes, statut, error }) {
  if (!etapes?.length) return "";
  const running = !statut && !error;
  const rows = etapes.map(({ acteur, action, detail }) =>
    `<li><b>${escapeHtml(acteur)}</b> ${escapeHtml(action)}${detail ? `<small>${escapeHtml(detail)}</small>` : ""}</li>`);
  return `<details class="steps"${running ? " open" : ""}><summary>${etapes.length} étape${etapes.length > 1 ? "s" : ""}</summary><ol>${rows.join("")}</ol></details>`;
}

function renderMeasures({ mesures: m, statut, verifiee, mode }) {
  if (!m || !statut) return "";
  const parts = [
    MODES[mode],
    `${m.duree.toLocaleString("fr")} s`,
    `${m.appels_llm} appel${m.appels_llm > 1 ? "s" : ""} au LLM`,
    `${(m.tokens_entree + m.tokens_sortie).toLocaleString("fr")} tokens`,
  ];
  if (statut === "repondu" && mode !== "classique" && verifiee) parts.push("validée par Reflection");
  return `<p class="measures">${parts.join(" · ")}</p>`;
}

const NOTICES = {
  information_absente: "Information introuvable",
  hors_perimetre: "Hors périmètre",
  bloque: "Demande bloquée",
};

function renderMessage(message) {
  let body;
  if (message.error) {
    body = `<div class="error" role="alert">${escapeHtml(message.error)}</div>`;
  } else if (NOTICES[message.statut]) {
    body = `<div class="insufficient"><strong>${NOTICES[message.statut]}</strong><p>${escapeHtml(message.reponse)}</p></div>`;
  } else if (message.reponse) {
    const doubtful = message.statut === "repondu" && message.mode !== "classique" && !message.verifiee;
    const warning = doubtful ? '<p class="warning">Reflection n\'a pas validé cette réponse. Vérifiez les sources.</p>' : "";
    body = `<div class="answer">${renderAnswer(message.reponse)}</div>${warning}`;
  } else {
    body = '<p class="pending">Recherche en cours…</p>';
  }
  return `<div class="user">${escapeHtml(message.question)}</div>${renderSteps(message)}${body}${renderSources(message.sources)}${renderMeasures(message)}`;
}

function renderThread() {
  const chat = current();
  $("welcome").hidden = Boolean(chat);
  $("thread").innerHTML = (chat?.messages ?? []).map((message) => `<article>${renderMessage(message)}</article>`).join("");
}

function renderNavigation() {
  const inChat = !$("chat-view").hidden;
  $("history").innerHTML = chats.length
    ? chats.map((chat) => `<button class="history-item" data-id="${chat.id}" aria-current="${inChat && chat.id === currentId}">${escapeHtml(chat.title)}</button>`).join("")
    : '<p class="history-empty">Vos questions apparaîtront ici.</p>';
  $("open-corpus").setAttribute("aria-current", String(!inChat && page === "data"));
  $("open-project").setAttribute("aria-current", String(!inChat && page === "project"));
  $("view-title").textContent = inChat ? current()?.title ?? "Nouvelle discussion" : PAGES[page].title;
  $("mode-label").hidden = !inChat;
}

function showChat(id) {
  currentId = id;
  $("chat-view").hidden = false;
  $("data-view").hidden = true;
  document.body.classList.remove("menu-open");
  save();
  renderNavigation();
  renderThread();
  $("scroll").scrollTop = $("scroll").scrollHeight;
}

async function readEvents(response, onEvent) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    const lines = (buffer + value).split("\n");
    buffer = lines.pop();
    lines.forEach((line) => onEvent(JSON.parse(line)));
  }
}

async function ask(question) {
  if (busy) return;
  busy = true;
  if (!current()) {
    currentId = crypto.randomUUID();
    chats.unshift({ id: currentId, title: question, messages: [] });
  }
  const chatId = currentId;
  const message = { question, mode: $("mode").value, etapes: [] };
  current().messages.push(message);
  showChat(chatId);
  updateComposer();

  const position = current().messages.length - 1;
  const refresh = () => {
    const article = currentId === chatId && $("thread").children[position];
    if (!article) return;
    const box = $("scroll");
    const follow = box.scrollHeight - box.scrollTop - box.clientHeight < 120;
    article.innerHTML = renderMessage(message);
    if (follow) box.scrollTop = box.scrollHeight;
  };

  try {
    const response = await fetch("/api/question", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, architecture: message.mode, discussion: chatId }),
    });
    if (!response.ok) throw new Error(response.statusText);
    await readEvents(response, ({ type, ...event }) => {
      if (type === "etape") message.etapes.push(event);
      if (type === "fin") Object.assign(message, event);
      if (type === "erreur") message.error = event.message;
      refresh();
    });
  } catch {
    message.error = "Le serveur ne répond pas. Relancez start.bat, puis réessayez.";
    refresh();
  }
  busy = false;
  save();
  updateComposer();
}

/* Corpus et index */
const fileOptions = (selected) => corpus.documents
  .map(({ file, title }) => `<option value="${file}"${file === selected ? " selected" : ""}>${escapeHtml(title)}</option>`)
  .join("");
const definitions = (entries) => Object.entries(entries)
  .map(([key, value]) => `<dt>${escapeHtml(key)}</dt><dd>${escapeHtml(value)}</dd>`)
  .join("");

const dataTabs = {
  documents() {
    const total = (key) => corpus.documents.reduce((sum, doc) => sum + doc[key], 0);
    const rows = corpus.documents.map((doc) => `<tr>
      <td><a href="/corpus/${doc.file}" target="_blank" rel="noopener">${escapeHtml(doc.title)}</a><small>${doc.file}</small></td>
      <td>PDF</td><td class="number">${doc.pages}</td><td class="number">${doc.size_kb} Ko</td><td class="number">${doc.chunks}</td>
      <td>${escapeHtml(doc.publisher)}<small>${escapeHtml(doc.license)}</small></td></tr>`);
    $("panel").innerHTML = `
      <p class="lead">${corpus.documents.length} documents chargés, ${total("pages")} pages, ${total("chunks")} chunks.</p>
      <table><thead><tr><th>Document</th><th>Format</th><th class="number">Pages</th><th class="number">Taille</th>
      <th class="number">Chunks</th><th>Source</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
  },

  async text(file = "hameconnage.pdf", page = 1) {
    const doc = corpus.documents.find((item) => item.file === file);
    const data = await getJson(`/api/text/${file}/${page}`);
    let section = "";
    const clean = data.clean.map((item) => {
      const heading = item.section === section ? "" : `<h4>${escapeHtml(item.section)}</h4>`;
      section = item.section;
      return `${heading}<p>${escapeHtml(item.text)}</p>`;
    });
    const options = Array.from({ length: doc.pages }, (_, i) => `<option${i + 1 === page ? " selected" : ""}>${i + 1}</option>`);
    $("panel").innerHTML = `
      <div class="filters"><label>Document <select id="file">${fileOptions(file)}</select></label>
      <label>Page <select id="page">${options.join("")}</select></label></div>
      <div class="compare"><div><h3>Extraction brute</h3><pre>${escapeHtml(data.raw)}</pre></div>
      <div><h3>Après nettoyage</h3>${clean.join("") || "<p>Page de références, écartée au nettoyage.</p>"}</div></div>`;
    $("file").onchange = (event) => dataTabs.text(event.target.value, 1);
    $("page").onchange = (event) => dataTabs.text(file, Number(event.target.value));
  },

  async chunks(file = "charles_ponzi.pdf") {
    const list = await getJson(`/api/chunks/${file}`);
    const { chunk_size: size, chunk_overlap: overlap } = corpus.settings;
    $("panel").innerHTML = `
      <div class="filters"><label>Document <select id="file">${fileOptions(file)}</select></label></div>
      <p class="lead">${list.length} chunks sur ${corpus.index.vectors}. Taille maximale ${size} caractères, recouvrement ${overlap}.</p>
      ${list.map(({ text, metadata }) => `<div class="chunk"><p>${escapeHtml(text)}</p>
        <dl>${definitions({ ...metadata, longueur: `${text.length} caractères` })}</dl></div>`).join("")}`;
    $("file").onchange = (event) => dataTabs.chunks(event.target.value);
  },

  index() {
    const { index, settings } = corpus;
    const most = Math.max(...Object.values(index.per_document));
    const bars = Object.entries(index.per_document)
      .map(([title, count]) => `<span>${escapeHtml(title)}</span><i style="width:${(count / most) * 100}%"></i><b>${count}</b>`);
    $("panel").innerHTML = `<div class="index"><dl>${definitions({
      "Vecteurs indexés": index.vectors,
      "Dimension": index.dimension,
      "Modèle d'embedding": index.model,
      "Vector store": index.store,
      "Collection": index.collection,
      "Type d'index": `${index.index_type}, distance ${index.space}`,
      "Top-k": settings.top_k,
      "LLM main": settings.modeles.main,
      "LLM specialist": settings.modeles.specialist,
      [`Vecteur ${index.sample_id}`]: `[${index.sample_vector.join(", ")}, …]`,
    })}</dl><h3>Vecteurs par document</h3><div class="bars">${bars.join("")}</div></div>`;
  },

  async base() {
    const { schema, tables } = await getJson("/api/base");
    const cell = (value) => (/^https?:/.test(value) ? `<a href="${escapeHtml(value)}" target="_blank" rel="noopener">Source</a>` : escapeHtml(value ?? "NULL"));
    const blocks = Object.entries(tables).map(([name, { colonnes, lignes }]) => `<h3>${name}</h3><div class="wide"><table>
      <thead><tr>${colonnes.map((column) => `<th>${column}</th>`).join("")}</tr></thead>
      <tbody>${lignes.map((line) => `<tr>${line.map((value) => `<td>${cell(value)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
    $("panel").innerHTML = `<div class="index">${blocks.join("")}<h3>Schéma</h3><pre class="query">${escapeHtml(schema)}</pre></div>`;
  },
};

const PAGES = {
  data: { title: "Sources de données", tabs: dataTabs,
    labels: { documents: "Documents", text: "Texte extrait", chunks: "Chunks", index: "Index", base: "Base SQL" } },
  project: { title: "Projet et résultats", tabs: projectTabs,
    labels: { architecture: "Architecture", tests: "Tests", comparaison: "Comparaison", rapport: "Rapport" } },
};

async function showPage(name, tab = Object.keys(PAGES[name].labels)[0]) {
  page = name;
  $("chat-view").hidden = true;
  $("data-view").hidden = false;
  document.body.classList.remove("menu-open");
  renderNavigation();
  $("tabs").innerHTML = Object.entries(PAGES[name].labels)
    .map(([key, label]) => `<button role="tab" data-tab="${key}" aria-selected="${key === tab}">${label}</button>`).join("");
  corpus ??= await getJson("/api/corpus");
  await PAGES[name].tabs[tab]();
  $("panel").scrollTop = 0;
}

/* Événements */
function updateComposer() {
  const box = $("question");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight}px`;
  $("send").disabled = busy || box.value.trim().length < 2;
}

function setTheme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("theme").querySelector("span").textContent = dark ? "Thème clair" : "Thème sombre";
  store.write("dark", dark);
}

$("question").addEventListener("input", updateComposer);
$("question").addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  $("composer").requestSubmit();
});
$("composer").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = $("question").value.trim();
  if (busy || question.length < 2) return;
  $("question").value = "";
  ask(question);
});
$("suggestions").addEventListener("click", ({ target }) => target.closest("button") && ask(target.textContent));
$("history").addEventListener("click", ({ target }) => target.dataset.id && showChat(target.dataset.id));
$("new-chat").addEventListener("click", () => {
  showChat(null);
  $("question").focus();
});
$("open-corpus").addEventListener("click", () => showPage("data"));
$("open-project").addEventListener("click", () => showPage("project"));
$("tabs").addEventListener("click", ({ target }) => target.dataset.tab && showPage(page, target.dataset.tab));
$("menu").addEventListener("click", () => document.body.classList.add("menu-open"));
$("scrim").addEventListener("click", () => document.body.classList.remove("menu-open"));
$("theme").addEventListener("click", () => setTheme(document.documentElement.dataset.theme !== "dark"));
$("mode").addEventListener("change", ({ target }) => store.write("mode", target.value));
$("thread").addEventListener("click", ({ target }) => {
  const cite = target.closest("button.cite");
  const source = cite?.closest("article").querySelector(`.source[data-rank="${cite.dataset.rank}"]`);
  if (!source) return;
  source.open = true;
  source.scrollIntoView({ block: "nearest", behavior: "smooth" });
  source.classList.add("flash");
  setTimeout(() => source.classList.remove("flash"), 1200);
});

drawIdentity();
setTheme(store.read("dark", false));
$("mode").value = store.read("mode", "multi");
$("suggestions").innerHTML = SUGGESTIONS.map((text) => `<li><button>${escapeHtml(text)}</button></li>`).join("");
renderNavigation();
renderThread();
