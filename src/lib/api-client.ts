const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public data?: any
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;

  const defaultOptions: RequestInit = {
    credentials: "include",
  };

  // Only set Content-Type if not already set and body is not FormData/URLSearchParams
  if (!options.headers) {
    options.headers = {};
  }
  if (!(options.body instanceof FormData) && !(options.body instanceof URLSearchParams)) {
    (options.headers as Record<string, string>)["Content-Type"] = "application/json";
  }

  // Add Authorization header if token exists in localStorage
  const token = localStorage.getItem("auth_token");
  if (token) {
    (options.headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(url, { ...defaultOptions, ...options });

  // Expired or foreign token (tokens are stored per origin and expire after ACCESS_TOKEN_EXPIRE_MINUTES):
  // forget it so the app falls back to the login page instead of failing on every call.
  if (response.status === 401 && token && !endpoint.startsWith("/api/v1/auth/login")) {
    localStorage.removeItem("auth_token");
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      errorData?.detail || "An error occurred",
      errorData
    );
  }

  return response.json();
}

export async function apiRequestMultipart<T>(
  endpoint: string,
  formData: FormData
): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;

  const headers: Record<string, string> = {};

  // Add Authorization header if token exists in localStorage
  const token = localStorage.getItem("auth_token");
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(url, {
    method: "POST",
    credentials: "include",
    headers,
    body: formData,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      errorData?.detail || "An error occurred",
      errorData
    );
  }

  return response.json();
}

/** Fetch an authenticated file as a Blob (downloads/previews need the Bearer token). */
export async function apiRequestBlob(endpoint: string): Promise<{ blob: Blob; filename?: string }> {
  const headers: Record<string, string> = {};
  const token = localStorage.getItem("auth_token");
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, { credentials: "include", headers });
  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new ApiError(response.status, errorData?.detail || "Téléchargement impossible", errorData);
  }

  // Content-Disposition: attachment; filename="x.pdf"  or  filename*=UTF-8''x.zip
  const disposition = response.headers.get("content-disposition") || "";
  const encoded = disposition.match(/filename\*=UTF-8''([^;]+)/i);
  const plain = disposition.match(/filename="?([^";]+)"?/i);
  const filename = encoded ? decodeURIComponent(encoded[1]) : plain?.[1];

  return { blob: await response.blob(), filename };
}

/** Download an authenticated file and save it with the browser. */
export async function downloadFile(endpoint: string, fallbackName: string): Promise<void> {
  const { blob, filename } = await apiRequestBlob(endpoint);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename || fallbackName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default apiRequest;
