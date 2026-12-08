// Member session (optional accounts, ADR 0008). Session cookie + CSRF.
import { api } from './api';

export interface MemberStats { recordings: number; approved: number; reviews: number; reviews_today: number }
export interface Me {
  authenticated: boolean;
  display_name?: string;
  show_on_leaderboard?: boolean;
  ui_language?: string;
  is_reviewer?: boolean;
  stats?: MemberStats;
  daily_votes?: number;
}

export const auth = $state<{ me: Me; ready: boolean }>({ me: { authenticated: false }, ready: false });

export async function refreshMe(): Promise<void> {
  try {
    auth.me = await api<Me>('auth/me');
  } catch {
    auth.me = { authenticated: false };
  }
  auth.ready = true;
}

export async function signup(body: Record<string, unknown>): Promise<void> {
  auth.me = await api<Me>('auth/signup', { body });
}

export async function login(username: string, password: string): Promise<void> {
  auth.me = await api<Me>('auth/login', { body: { username, password } });
}

export async function logout(): Promise<void> {
  auth.me = await api<Me>('auth/logout', { body: {} });
}

export async function updateMe(body: Record<string, unknown>): Promise<void> {
  auth.me = await api<Me>('auth/me', { body });
}
