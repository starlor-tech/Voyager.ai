const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function getStoredAuth() {
  return {
    accessToken: localStorage.getItem("access_token"),
    refreshToken: localStorage.getItem("refresh_token"),
    userId: localStorage.getItem("user_id"),
  };
}

export function saveAuth({ access_token, refresh_token, user_id }) {
  if (access_token) localStorage.setItem("access_token", access_token);
  if (refresh_token !== undefined) {
    if (refresh_token) localStorage.setItem("refresh_token", refresh_token);
    else localStorage.removeItem("refresh_token");
  }
  if (user_id) localStorage.setItem("user_id", user_id);
}

export function clearAuth() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("user_id");
}

export async function tryRefreshSession() {
  const { refreshToken } = getStoredAuth();
  if (!refreshToken) return null;

  try {
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!res.ok) {
      clearAuth();
      return null;
    }
    const data = await res.json();
    saveAuth(data);
    return data;
  } catch {
    return null;
  }
}

export async function apiFetch(path, options = {}, retry = true) {
  const { accessToken } = getStoredAuth();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
  };

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });

  // If 1-hour access token expired, silently refresh using 10-day Remember Me token
  if (res.status === 401 && retry) {
    const refreshed = await tryRefreshSession();
    if (refreshed?.access_token) {
      return apiFetch(path, options, false);
    }
    clearAuth();
    window.dispatchEvent(new Event("auth:expired"));
  }

  return res;
}