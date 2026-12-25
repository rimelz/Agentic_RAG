/* Page « Projet » : architecture, tests, comparaison et rapport. */
import { $, escapeHtml, getJson } from "./commun.js";

const SYSTEMS = { classique: "Classic RAG", unique: "Single Agent", multi: "Multi-Agent" };
const number = (value, digits = 0) => value.toLocaleString("fr", { minimumFractionDigits: digits, maximumFractionDigits: digits });

/* Explications courtes, pour le lecteur. Les descriptions du code, elles, sont écrites pour le LLM. */
const STEPS = [
  ["Guardrails", "Contrôle la question. Une attaque est bloquée."],
  ["Orchestrator", "Choisit les agents utiles et donne une mission à chacun."],
  ["Specialized Agents", "Cherchent chacun dans leur source, puis rendent compte."],
  ["Reflection", "Compare la réponse aux sources. Une erreur est renvoyée une fois pour correction."],
  ["Final Answer", "Affiche la réponse avec ses sources."],
];
const ROLES = {
  "Documents Agent": "Raconte une affaire, explique un mécanisme, donne des conseils aux victimes.",
  "SQL Agent": "Trouve les montants et les peines, calcule les totaux et les moyennes.",
  "Web Agent": "Cherche l'actualité et les affaires absentes des deux autres sources.",
  "Analyst Agent": "Donne un score de risque à un message suspect et explique chaque signal.",
};

/* Schéma */
const box = (x, y, width, label, kind = "") => `<g class="box ${kind}"><rect x="${x}" y="${y}" width="${width}" height="46" rx="9"/>
  ${label.split("\n").map((line, i, all) => `<text x="${x + width / 2}" y="${y + 28 + (i - (all.length - 1) / 2) * 16}">${line}</text>`).join("")}</g>`;
const arrow = (path, both) => `<path class="arrow" d="${path}" marker-end="url(#head)"${both ? ' marker-start="url(#head)"' : ""}/>`;

function diagram(center, columns) {
  const width = 150;
  const gap = (900 - columns.length * width) / (columns.length + 1);
  const cells = columns.map(([name, data], i) => {
    const x = gap + i * (width + gap);
    const middle = x + width / 2;
    return arrow(`M${450 + (i - (columns.length - 1) / 2) * 26} 128 L${middle} 208`, true) + box(x, 212, width, name, "agent")
      + `<path class="link" d="M${middle} 258V296"/>` + box(x, 296, width, data, "data");
  });
  return `<svg class="diagram" viewBox="0 0 900 350" role="img" aria-label="Architecture ${center}">
    <defs><marker id="head" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L8 4L0 8z"/></marker></defs>
    ${box(10, 78, 120, "Question")}${box(180, 78, 130, "Guardrails")}${box(365, 78, 170, center, "main")}${box(590, 78, 130, "Reflection")}${box(770, 78, 120, "Final\nAnswer")}
    ${arrow("M130 101H176")}${arrow("M310 101H361")}${arrow("M535 101H586")}${arrow("M720 101H766")}
    ${arrow("M655 78C640 42 500 42 470 74")}<text class="note-text" x="563" y="42">revise</text>
    ${arrow("M245 78C300 -6 770 -6 828 74")}<text class="note-text" x="330" y="22">blocked</text>
    ${cells.join("")}</svg>`;
}

const table = (head, rows) => `<div class="wide"><table><thead><tr>${head.map((cell) => `<th>${cell}</th>`).join("")}</tr></thead>
  <tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;

/* Un cadre par mesure, car les unités diffèrent. */
function bars(title, values, digits, max = Math.max(...Object.values(values))) {
  const rows = Object.entries(values).map(([system, value]) => `<span>${SYSTEMS[system]}</span>
    <div class="bar"><i class="${system}" style="width:${max ? (value / max) * 100 : 0}%"></i></div><b>${number(value, digits)}</b>`);
  return `<section class="measure"><h4>${title}</h4><div class="bars">${rows.join("")}</div></section>`;
}

const EMPTY = '<p class="lead">Aucun résultat enregistré. Lancez les commandes d\'évaluation du README.</p>';

export const projectTabs = {
  async architecture() {
    const { agents, modeles, limites } = await getJson("/api/architecture");
    $("panel").innerHTML = `<div class="index">
      <h3 class="centered">Multi-Agent, architecture principale</h3>
      ${diagram("Orchestrator", [["Documents Agent", "Chroma, 5 PDF"], ["SQL Agent", "SQLite, 3 tables"], ["Web Agent", "DuckDuckGo"], ["Analyst Agent", "Risk Rules"]])}
      <ol class="flow">${STEPS.map(([name, text]) => `<li><b>${name}</b><span>${text}</span></li>`).join("")}</ol>
      <h3 class="centered">Single Agent, architecture alternative</h3>
      <p class="centered">Un seul agent utilise lui-même les trois outils. Le reste est identique.</p>
      ${diagram("Single Agent", [["Documents Tool", "Chroma, 5 PDF"], ["SQL Tool", "SQLite, 3 tables"], ["Web Tool", "DuckDuckGo"]])}
      <h3>Specialized Agents</h3>
      ${table(["Agent", "Tool", "Rôle"], agents.map((agent) => [`<b class="nowrap">${escapeHtml(agent.nom)}</b>`, `<code>${agent.outil}</code>`, escapeHtml(ROLES[agent.nom] ?? agent.description)]))}
      <h3>Modèles et limites</h3>
      ${table(["Réglage", "Valeur"], [...Object.entries(modeles), ...Object.entries(limites)].map(([name, value]) => [escapeHtml(name), `<code>${escapeHtml(value)}</code>`]))}</div>`;
  },

  async tests() {
    const { tests } = await getJson("/api/resultats");
    if (!tests.length) { $("panel").innerHTML = EMPTY; return; }
    const passed = tests.filter((test) => test.reussi).length;
    $("panel").innerHTML = `<p class="lead">${passed} tests fonctionnels réussis sur ${tests.length}, avec les vrais modèles. Cliquez sur un test pour voir la réponse et les étapes.</p>
      ${tests.map((test) => `<details class="test"><summary><span class="badge ${test.reussi ? "ok" : "ko"}">${test.reussi ? "Réussi" : "Échec"}</span>
        <b>${test.id}</b> ${escapeHtml(test.cas)}<small>${number(test.mesures.duree, 1)} s</small></summary>
        <p><b>Question</b> ${escapeHtml(test.question)}</p><p><b>Réponse</b> ${escapeHtml(test.reponse)}</p>
        ${test.ecarts.length ? `<p><b>Écart</b> ${escapeHtml(test.ecarts.join(", "))}</p>` : ""}
        <ol>${test.etapes.map((step) => `<li><b>${escapeHtml(step.acteur)}</b> ${escapeHtml(step.action)}</li>`).join("")}</ol></details>`).join("")}`;
  },

  async comparaison() {
    const { graphiques, tableaux } = await getJson("/api/resultats");
    if (!graphiques) { $("panel").innerHTML = EMPTY; return; }
    const tables = tableaux.map(([title, [head, ...rows]]) => `<h3>${escapeHtml(title)}</h3>${table(head.map(escapeHtml), rows.map((row) => row.map(escapeHtml)))}`);
    $("panel").innerHTML = `<div class="index"><p class="lead">12 questions (6 Documents, 2 SQL, 2 Web, 2 Combinées), posées à chaque système avec les mêmes modèles.</p>
      <h3>Exactitude par type de question (%)</h3>
      <div class="measures-grid pairs">${Object.entries(graphiques.exactitude).map(([category, values]) => bars(category, values, 0, 100)).join("")}</div>
      <h3>Coût moyen par question</h3>
      <div class="measures-grid">${graphiques.cout.map(([title, values, digits]) => bars(title, values, digits)).join("")}</div>${tables.join("")}</div>`;
  },

  rapport() {
    $("panel").innerHTML = `<p class="lead"><a href="/rapport/rapport.pdf" target="_blank" rel="noopener">Ouvrir le rapport dans un nouvel onglet</a></p>
      <iframe class="report" src="/rapport/rapport.pdf" title="Rapport du projet"></iframe>`;
  },
};
