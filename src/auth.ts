const configuredApiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();
export const API_BASE_URL = (configuredApiBaseUrl || "http://127.0.0.1:8000").replace(/\/+$/, "");

export interface AuthUser {
    id: number;
    username: string;
}

export async function readAuthUser(response: Response): Promise<AuthUser> {
    const data: unknown = await response.json();
    if (
        typeof data !== "object" || data === null ||
        !("id" in data) || typeof data.id !== "number" ||
        !("username" in data) || typeof data.username !== "string"
    ) {
        throw new Error("用户信息读取失败，请重新登录");
    }
    return { id: data.id, username: data.username };
}
