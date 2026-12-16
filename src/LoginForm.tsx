import { useState, type FormEvent } from "react";
import { API_BASE_URL, readAuthUser, type AuthUser } from "./auth";

interface LoginFormProps {
    onLogin: (user: AuthUser) => void;
}

// 表单只负责登录，成功后通知外层入口切换页面。
export default function LoginForm({ onLogin }: LoginFormProps) {
    const [username, setUsername] = useState("");
    const [password, setPassword] = useState("");
    const [message, setMessage] = useState("");
    const [isSubmitting, setIsSubmitting] = useState(false);

    async function handleLogin(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (isSubmitting) return;
        setMessage("");
        setIsSubmitting(true);

        try {
            const response = await fetch(`${API_BASE_URL}/auth/login`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ username: username.trim(), password }),
            });
            if (!response.ok) {
                const data: { detail?: unknown } = await response.json();
                throw new Error(typeof data.detail === "string"
                    ? data.detail : "登录失败，请检查输入内容");
            }

            // 再查询一次，确认浏览器确实保存并携带了登录 Cookie。
            const sessionResponse = await fetch(`${API_BASE_URL}/auth/me`, {
                credentials: "include",
                cache: "no-store",
            });
            if (!sessionResponse.ok) {
                throw new Error("无法保持登录，请确认浏览器允许此站点的 Cookie，并检查前后端地址与 Cookie 配置。");
            }
            const user = await readAuthUser(sessionResponse);
            setPassword("");
            onLogin(user);
        } catch (error: unknown) {
            setMessage(error instanceof Error ? error.message : "登录失败，请稍后重试");
        } finally {
            setIsSubmitting(false);
        }
    }

    return (
        <form className="login-form" onSubmit={handleLogin} aria-label="账号登录" aria-busy={isSubmitting}>
            <label>
                用户名
                <input type="text" autoComplete="username" value={username}
                    onChange={(event) => setUsername(event.target.value)}
                    minLength={3} maxLength={32} required disabled={isSubmitting} />
            </label>
            <label>
                密码
                <input type="password" autoComplete="current-password" value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    maxLength={128} required disabled={isSubmitting} />
            </label>
            {message && <p className="auth-error" role="alert">{message}</p>}
            <button className="auth-primary" type="submit" disabled={isSubmitting}>
                {isSubmitting ? "正在登录..." : "登录"}
            </button>
        </form>
    );
}
