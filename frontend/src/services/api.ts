import axios from "axios";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

export const api = axios.create({
  baseURL: API_BASE,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("texvision_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original?._retry) {
      original._retry = true;
      const refresh = localStorage.getItem("texvision_refresh_token");
      if (refresh) {
        try {
          const r = await axios.post(`${API_BASE}/auth/token/refresh/`, { refresh });
          localStorage.setItem("texvision_access_token", r.data.access);
          if (r.data.refresh) {
            localStorage.setItem("texvision_refresh_token", r.data.refresh);
          }
          original.headers.Authorization = `Bearer ${r.data.access}`;
          return api(original);
        } catch {
          localStorage.removeItem("texvision_access_token");
          localStorage.removeItem("texvision_refresh_token");
        }
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (detail && typeof detail === "object") {
      return Object.entries(detail)
        .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : String(v)}`)
        .join(" | ");
    }
    return err.message;
  }
  return err instanceof Error ? err.message : "An unexpected error occurred.";
}
