// Thin client for the FastAPI backend. Set VITE_API_URL at build time (e.g. in Vercel's
// project settings). When it is empty the app runs in demo mode with the bundled catalog.
const RAW = import.meta.env.VITE_API_URL || "";

export const API_URL = RAW.replace(/\/+$/, "");
export const HAS_BACKEND_URL = API_URL.length > 0;

/** Turn an image path from the catalog into a loadable URL. */
export function imageUrl(path) {
  if (!path) return "";
  if (/^(https?:|data:|blob:)/.test(path)) return path;
  if (path.startsWith("/demo/")) return path; // served by this site
  return `${API_URL}${path}`; // served by the backend
}

async function request(path, options = {}, timeoutMs = 30000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_URL}${path}`, { ...options, signal: controller.signal });
    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      try {
        const body = await response.json();
        if (body && body.detail) {
          detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
        }
      } catch {
        /* response had no JSON body */
      }
      throw new Error(detail);
    }
    return await response.json();
  } catch (err) {
    if (err.name === "AbortError") throw new Error("The server took too long to respond.");
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

/** Resolves to the health payload when the backend is up and has an index, otherwise null. */
export async function checkHealth(timeoutMs = 15000) {
  if (!HAS_BACKEND_URL) return null;
  try {
    const body = await request("/api/health", {}, timeoutMs);
    return body.status === "ok" ? body : null;
  } catch {
    return null;
  }
}

export const fetchCatalog = () => request("/api/catalog", {}, 60000);

export function searchLive({ query, file, k, mode = "semantic" }) {
  const form = new FormData();
  if (query) form.append("query", query);
  if (file) form.append("file", file);
  form.append("k", String(k));
  form.append("mode", mode);
  return request("/api/search", { method: "POST", body: form });
}

export const similarLive = (id, k) => request(`/api/similar/${encodeURIComponent(id)}?k=${k}`);

export async function fetchEvaluation() {
  try {
    return await request("/api/evaluation");
  } catch {
    return { available: false };
  }
}
