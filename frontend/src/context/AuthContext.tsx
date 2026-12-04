import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { UserProfile } from "../types";

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (payload: {
    username: string;
    email: string;
    full_name: string;
    password: string;
    confirm_password: string;
    role_code: string;
    department?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem("texvision_access_token");
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<UserProfile>("/auth/me/");
      setUser(res.data);
    } catch {
      localStorage.removeItem("texvision_access_token");
      localStorage.removeItem("texvision_refresh_token");
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (username: string, password: string) => {
    const res = await api.post<{ user: UserProfile; access: string; refresh: string }>("/auth/login/", {
      username,
      password,
    });
    localStorage.setItem("texvision_access_token", res.data.access);
    localStorage.setItem("texvision_refresh_token", res.data.refresh);
    setUser(res.data.user);
  };

  const register = async (payload: {
    username: string;
    email: string;
    full_name: string;
    password: string;
    confirm_password: string;
    role_code: string;
    department?: string;
  }) => {
    const res = await api.post<{ user: UserProfile; access: string; refresh: string }>("/auth/register/", payload);
    localStorage.setItem("texvision_access_token", res.data.access);
    localStorage.setItem("texvision_refresh_token", res.data.refresh);
    setUser(res.data.user);
  };

  const logout = async () => {
    const refresh = localStorage.getItem("texvision_refresh_token");
    try {
      if (refresh) {
        await api.post("/auth/logout/", { refresh });
      }
    } catch {
      // ignore logout network errors
    } finally {
      localStorage.removeItem("texvision_access_token");
      localStorage.removeItem("texvision_refresh_token");
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
