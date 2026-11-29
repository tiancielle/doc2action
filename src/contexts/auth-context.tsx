"use client";

import { createContext, useContext, useState, ReactNode, useEffect } from "react";
import { User, UserRole } from "@/lib/types";
import { login as authServiceLogin, logout as authServiceLogout, getCurrentUserFromAPI } from "@/services/auth-service";

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // Check for existing session on mount by calling the API
    const checkSession = async () => {
      try {
        const currentUser = await getCurrentUserFromAPI();
        setUser(currentUser);
      } catch (error) {
        // 401 est normal quand non connecté - pas d'erreur
        setUser(null);
      } finally {
        setIsLoading(false);
      }
    };
    checkSession();
  }, []);

  const login = async (email: string, password: string) => {
    const session = await authServiceLogin(email, password);
    setUser(session.user);
  };

  const logout = async () => {
    await authServiceLogout();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
