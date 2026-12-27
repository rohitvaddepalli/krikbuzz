import { create } from "zustand";
import type { User } from "../types/api";

const STORAGE_KEY = "krikbuzz_auth";

interface AuthState {
  token: string | null;
  user: User | null;
  setSession: (token: string, user: User) => void;
  clearSession: () => void;
}

function loadPersisted(): { token: string | null; user: User | null } {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { token: null, user: null };
    const parsed = JSON.parse(raw);
    if (parsed?.token && parsed?.user?.id) {
      return { token: String(parsed.token), user: parsed.user as User };
    }
  } catch {
    // ignore storage errors
  }
  return { token: null, user: null };
}

const initial = loadPersisted();

export const useAuthStore = create<AuthState>((set) => ({
  token: initial.token,
  user: initial.user,
  setSession: (token, user) => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ token, user }));
    } catch {
      // ignore storage errors
    }
    set({ token, user });
  },
  clearSession: () => {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
    set({ token: null, user: null });
  },
}));
