/* Fonctions partagées par app.js et projet.js. */
export const $ = (id) => document.getElementById(id);
const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
/* Tout texte venant du serveur passe ici avant d'être affiché : aucun code HTML n'est exécuté. */
export const escapeHtml = (text) => String(text).replace(/[&<>"']/g, (char) => ENTITIES[char]);
export const getJson = async (url) => (await fetch(url)).json();
