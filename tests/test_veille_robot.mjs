import { veiller } from "../worker/logique.js";
const kv = new Map(); const env = { GITHUB_JETON: "x", EQUIPES: { get: async k => kv.get(k) ?? null, put: async (k, v) => kv.set(k, v) } };
const appels = []; globalThis.fetch = async (url, o) => { appels.push(JSON.parse(o.body).inputs.compte); return { status: 204 }; };
kv.set("veilles", JSON.stringify({ veilles: { Martin: ["2026-11-14T00:00:00Z"], Marie: ["2026-11-14T00:08:00Z"], William: ["2026-11-14T02:30:00Z"] } }));
const t = s => Date.parse(s);
const r = [];
r.push(await veiller(env, t("2026-11-13T23:40:00Z")));   // trop tôt
r.push(await veiller(env, t("2026-11-13T23:55:00Z")));   // Martin à l'heure (départ 23:54), Marie regroupée
r.push(await veiller(env, t("2026-11-14T00:00:00Z")));   // déjà fait
r.push(await veiller(env, t("2026-11-14T02:25:00Z")));   // William seul
r.push(await veiller(env, t("2026-11-14T03:00:00Z")));   // rien
console.log(JSON.stringify(r)); console.log(JSON.stringify(appels));
// node tests/test_veille_robot.mjs : s'arrête en erreur si le robot ne relance pas comme prévu
if (JSON.stringify(appels) !== JSON.stringify(["", "William"])) { console.error("robot de veille : relances inattendues"); process.exit(1); }
