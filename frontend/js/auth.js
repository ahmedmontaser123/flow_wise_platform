const TOKEN_KEY = "flowwise.hr.access_token";
const EXPIRY_KEY = "flowwise.hr.expires_at";
let expiryTimer = null;

function tokenExpired() {
  const expiresAt = Number(sessionStorage.getItem(EXPIRY_KEY));
  return !expiresAt || Date.now() >= expiresAt;
}

export const auth = {
  save(tokenResponse) {
    sessionStorage.setItem(TOKEN_KEY, tokenResponse.access_token);
    const expiresIn = Number(tokenResponse.expires_in);
    const expiresAt = Date.now() + expiresIn * 1000;
    sessionStorage.setItem(EXPIRY_KEY, String(expiresAt));
    if (expiryTimer) window.clearTimeout(expiryTimer);
    expiryTimer = window.setTimeout(() => {
      this.clear();
      window.dispatchEvent(new Event("flowwise:session-expired"));
    }, Math.max(0, expiresAt - Date.now()));
  },

  getToken() {
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (!token) return null;
    if (tokenExpired()) {
      this.clear();
      window.dispatchEvent(new Event("flowwise:session-expired"));
      return null;
    }
    return token;
  },

  clear() {
    if (expiryTimer) window.clearTimeout(expiryTimer);
    expiryTimer = null;
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(EXPIRY_KEY);
  },

  isAuthenticated() {
    return Boolean(this.getToken());
  },
};
