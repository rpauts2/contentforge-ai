"use client";

const ADMIN_KEY = "cf_admin_token";
const USER_KEY = "cf_user_token";

export function getAdminToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem(ADMIN_KEY) ?? "";
}

export function setAdminToken(token: string): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(ADMIN_KEY, token);
  } else {
    window.localStorage.removeItem(ADMIN_KEY);
  }
}

export function getUserToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem(USER_KEY) ?? "";
}

export function setUserToken(token: string): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(USER_KEY, token);
  } else {
    window.localStorage.removeItem(USER_KEY);
  }
}

/** Returns Authorization header. User session token has priority over admin token,
 * because logged-in users hit /articles/generate via require_admin_or_user, which
 * accepts both. The admin token is only useful when no user is logged in. */
export function authHeaders(): Record<string, string> {
  const userToken = getUserToken();
  if (userToken) return { Authorization: `Bearer ${userToken}` };
  const adminToken = getAdminToken();
  return adminToken ? { Authorization: `Bearer ${adminToken}` } : {};
}
