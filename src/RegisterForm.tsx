import { useState, type FormEvent } from "react";
import { API_BASE_URL } from "./auth";

interface RegisterFormProps {
    onRegistered: () => void;
    onBack: () => void;
}

export default function RegisterForm({
    onRegistered,
    onBack,
}: RegisterFormProps) {
    const [username, setUsername] = useState("");
    const [password, setPassword] = useState("");
    const [confirmation, setConfirmation] = useState("");
    const [message, setMessage] = useState("");
    const [isSubmitting, setIsSubmitting] = useState(false);

    async function handleRegister(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (isSubmitting) return;
        if (password !== confirmation) {
            setMessage("两次输入的密码不一致");
            return;
        }

        setMessage("");
        setIsSubmitting(true);

        try {
            const response = await fetch(`${API_BASE_URL}/auth/register`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    username: username.trim(),
                    password,
                }),
            });

            if (!response.ok) {
                const data: { detail?: unknown } = await response.json();
                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : "注册失败，请检查用户名和密码格式"
                );
            }

            setPassword("");
            setConfirmation("");
            onRegistered();
        } catch (error: unknown) {
            setMessage(
                error instanceof Error
                    ? error.message
                    : "注册失败，请稍后重试"
            );
        } finally {
            setIsSubmitting(false);
        }
    }

    return (
        <form
            className="login-form"
            onSubmit={handleRegister}
            aria-label="注册账号"
            aria-busy={isSubmitting}
        >
            <label>
                用户名
                <input
                    type="text"
                    autoComplete="username"
                    value={username}
                    onChange={(event) => setUsername(event.target.value)}
                    minLength={3}
                    maxLength={32}
                    pattern="[a-zA-Z0-9_]+"
                    title="用户名为 3～32 位，只能包含英文字母、数字和下划线"
                    required
                    disabled={isSubmitting}
                />
            </label>

            <label>
                密码（8～128 个字符）
                <input
                    type="password"
                    autoComplete="new-password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    minLength={8}
                    maxLength={128}
                    required
                    disabled={isSubmitting}
                />
            </label>

            <label>
                确认密码
                <input type="password" autoComplete="new-password" value={confirmation}
                    onChange={(event) => setConfirmation(event.target.value)}
                    minLength={8} maxLength={128} required disabled={isSubmitting} />
            </label>

            {message && <p className="auth-error" role="alert">{message}</p>}

            <button
                className="auth-primary"
                type="submit"
                disabled={isSubmitting}
            >
                {isSubmitting ? "正在注册..." : "注册"}
            </button>

            <button
                className="auth-link"
                type="button"
                onClick={onBack}
                disabled={isSubmitting}
            >
                返回登录
            </button>
        </form>
    );
}
