import { AppUser, UserRole } from "@/lib/types";
import apiRequest from "@/lib/api-client";

function toUser(u: any): AppUser {
  return {
    id: u.id.toString(),
    fullName: u.full_name,
    email: u.email,
    role: u.role,
    isActive: u.is_active,
    createdAt: u.created_at,
  };
}

export async function getUsers(): Promise<AppUser[]> {
  const response = await apiRequest<any[]>("/api/v1/users");
  return response.map(toUser);
}

export async function createUser(data: {
  fullName: string;
  email: string;
  role: UserRole;
  password: string;
}): Promise<AppUser> {
  const response = await apiRequest<any>("/api/v1/users", {
    method: "POST",
    body: JSON.stringify({
      full_name: data.fullName.trim(),
      email: data.email.trim(),
      role: data.role,
      password: data.password,
    }),
  });
  return toUser(response);
}

/** Returns the server message (deleted, or deactivated when the user owns resources). */
export async function deleteUser(id: string): Promise<string> {
  const response = await apiRequest<{ message: string }>(`/api/v1/users/${id}`, { method: "DELETE" });
  return response.message;
}
