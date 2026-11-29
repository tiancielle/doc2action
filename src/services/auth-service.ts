import { User, UserRole } from "@/lib/types";
import apiRequest from "@/lib/api-client";

// Demo accounts for testing
export const DEMO_ACCOUNTS = {
  student: {
    email: "etudiant@demo.com",
    password: "demo123",
    role: "student" as UserRole,
  },
  professor: {
    email: "professeur@demo.com",
    password: "demo123",
    role: "professor" as UserRole,
  },
  admin: {
    email: "admin@demo.com",
    password: "demo123",
    role: "admin" as UserRole,
  },
};

interface AuthSession {
  user: User;
  token: string;
}

let currentSession: AuthSession | null = null;

export async function login(email: string, password: string): Promise<AuthSession> {
  const params = new URLSearchParams();
  params.append("username", email);
  params.append("password", password);

  const response = await apiRequest<{ access_token: string; user: any }>("/api/v1/auth/login", {
    method: "POST",
    body: params,
  });

  // Store token in localStorage
  localStorage.setItem("auth_token", response.access_token);

  // Convert API user to frontend User type
  const user: User = {
    id: response.user.id.toString(),
    fullName: response.user.full_name,
    email: response.user.email,
    role: response.user.role as UserRole,
    classId: "class-1",
  };

  currentSession = {
    user,
    token: response.access_token,
  };

  return currentSession;
}

export async function logout(): Promise<void> {
  await apiRequest("/api/v1/auth/logout", { method: "POST" });
  localStorage.removeItem("auth_token");
  currentSession = null;
}

export async function getCurrentUserFromAPI(): Promise<User | null> {
  try {
    const response = await apiRequest<any>("/api/v1/auth/me");
    const user: User = {
      id: response.id.toString(),
      fullName: response.full_name,
      email: response.email,
      role: response.role as UserRole,
      classId: "class-1",
    };
    currentSession = {
      user,
      token: "", // Token is managed by cookies
    };
    return user;
  } catch (error) {
    currentSession = null;
    return null;
  }
}

export function getCurrentSession(): AuthSession | null {
  return currentSession;
}

export function isAuthenticated(): boolean {
  return currentSession !== null;
}

export function getCurrentUser(): User | null {
  return currentSession?.user || null;
}

export function getCurrentUserRole(): UserRole | null {
  return currentSession?.user.role || null;
}
