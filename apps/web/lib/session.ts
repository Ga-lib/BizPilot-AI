export const SESSION_COOKIE = 'bizpilot_session';
export const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

type Session = { access_token: string; expires_in: number };

function getToken(): string {
  const entry = document.cookie.split('; ').find(item => item.startsWith(SESSION_COOKIE + '='));
  return entry ? entry.slice(SESSION_COOKIE.length + 1) : '';
}

function writeCookie(value: string, maxAge: number) {
  const secure = window.location.protocol === 'https:' ? '; Secure' : '';
  document.cookie = `${SESSION_COOKIE}=${value}; Path=/; Max-Age=${maxAge}; SameSite=Lax${secure}`;
}

function endSession() {
  writeCookie('', 0);
  window.location.replace('/login');
}

async function request(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(API + path, init);
  } catch {
    // The free server sleeps when idle, so a failed connection is usually a cold start.
    throw new Error('Could not reach the server. It may be waking up, so please try again in a minute.');
  }
}

/** Calls the API as the signed-in user. An expired session goes back to the login page. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set('Authorization', 'Bearer ' + getToken());
  const response = await request(path, { ...init, headers });
  if (response.status === 401) {
    endSession();
    throw new Error('Your session expired. Please sign in again.');
  }
  return response;
}

/** Turns an API error body into one readable sentence. */
export async function errorMessage(response: Response, fallback: string): Promise<string> {
  const body = await response.json().catch(() => null);
  return typeof body?.detail === 'string' ? body.detail : fallback;
}

export async function authenticate(mode: 'login' | 'signup', email: string, password: string) {
  const response = await request(`/api/v1/auth/${mode}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) throw new Error(await errorMessage(response, 'Check your email and password, then try again.'));
  const session: Session = await response.json();
  writeCookie(session.access_token, session.expires_in);
}

export async function signOut() {
  await apiFetch('/api/v1/auth/logout', { method: 'POST' }).catch(() => undefined);
  endSession();
}
