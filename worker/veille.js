// Robot de veille (Cloudflare Worker) : point d'entrée du déclencheur toutes les 5 min. Logique : logique.js.
import { veiller, FLUX_FOOT } from "./logique.js";

export default {
  async scheduled(evenement, env, ctx) {
    // NBA et foot (onglet Foot) : chacun ses heures de veille, son dépôt et son jeton
    ctx.waitUntil(Promise.all([veiller(env, evenement.scheduledTime), veiller(env, evenement.scheduledTime, FLUX_FOOT)]));
  },
};
