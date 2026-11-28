import { API_BASE_URL } from "./config.js";
import { auth } from "./auth.js";

export class ApiError extends Error {
  constructor(status, message, payload) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

function messageFromPayload(payload, status) {
  const detail = payload && (payload.detail || payload.message);
  if (Array.isArray(detail)) {
    return detail
      .map((item) => item.msg || JSON.stringify(item))
      .join("; ");
  }
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") return JSON.stringify(detail);
  return `Request failed (${status})`;
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");

  const token = options.auth === false ? null : auth.getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let body;
  if (options.form instanceof FormData) {
    body = options.form;
  } else if (options.urlencoded) {
    headers.set("Content-Type", "application/x-www-form-urlencoded");
    body = new URLSearchParams(options.urlencoded);
  } else if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(options.body);
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: options.method || "GET",
      headers,
      body,
    });
  } catch (error) {
    throw new ApiError(0, "Could not reach the API. Check that the backend is running and the API URL is correct.", error);
  }

  if (response.status === 204) {
    if (!response.ok) throw new ApiError(response.status, `Request failed (${response.status})`);
    return null;
  }

  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { detail: text };
    }
  }

  if (!response.ok) {
    if (response.status === 401) {
      auth.clear();
      window.dispatchEvent(new Event("flowwise:session-expired"));
    }
    throw new ApiError(response.status, messageFromPayload(payload, response.status), payload);
  }
  return payload;
}

export const api = {
  get: (path, options = {}) => request(path, options),
  post: (path, body, options = {}) => request(path, { ...options, method: "POST", body }),
  patch: (path, body) => request(path, { method: "PATCH", body }),
  delete: (path) => request(path, { method: "DELETE" }),
  login: (path, urlencoded) => request(path, { method: "POST", urlencoded, auth: false }),
  register: (path, body) => request(path, { method: "POST", body, auth: false }),
};
