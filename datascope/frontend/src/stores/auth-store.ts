/**
 * Estado global de autenticación con Zustand.
 * El access token se almacena SOLO en memoria — nunca en localStorage.
 */
import { create } from "zustand";
import { setAccessToken } from "@/lib/api-client";
import type { User } from "@/lib/types";

interface AuthState {
  user: User | null;
  isLoading: boolean;
  setUser: (user: User | null) => void;
  login: (token: string, user: User) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isLoading: true,

  setUser: (user) => set({ user, isLoading: false }),

  login: (token, user) => {
    setAccessToken(token);
    set({ user, isLoading: false });
  },

  logout: () => {
    setAccessToken(null);
    set({ user: null, isLoading: false });
  },
}));
