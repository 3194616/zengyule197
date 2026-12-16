import { API_BASE_URL } from "./auth";

export const SESSION_EXPIRED_EVENT = "study-session-expired";
let sessionVersion = 0;

// 登录/退出时递增，防止上个账号尚未结束的请求影响新账号。
export function resetSessionRequests() {
    sessionVersion += 1;
}

export async function apiFetch(path: string, options: RequestInit = {}): Promise<Response> {
    const requestVersion = sessionVersion;
    const response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        credentials: "include",
        cache: "no-store",
    });
    if (requestVersion !== sessionVersion) {
        throw new Error("账号已切换，忽略之前的请求结果");
    }
    if (response.status === 401) {
        window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
        throw new Error("登录已失效，请重新登录");
    }
    return response;
}
