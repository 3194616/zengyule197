import { useState, type FormEvent } from "react";
import { apiFetch } from "./api";
import { API_BASE_URL } from "./auth";

async function readError(response: Response) {
    const data = await response.json();
    return typeof data.detail === "string" ? data.detail : "请检查输入内容后重试。";
}

export function RecoverySettings() {
    const [open, setOpen] = useState(false);
    const [code, setCode] = useState("");
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);

    async function generate(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        const form = event.currentTarget;
        const currentPassword = new FormData(form).get("password");
        setBusy(true);
        setError("");
        try {
            const response = await apiFetch("/auth/recovery-code", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ current_password: currentPassword }),
            });
            if (!response.ok) throw new Error(await readError(response));
            const data = await response.json();
            form.reset();
            setCode(data.recovery_code);
        } catch (err) {
            setError(err instanceof Error ? err.message : "生成失败，请重试。");
        } finally {
            setBusy(false);
        }
    }

    return <section className="recovery-settings">
        <button type="button" className="auth-link" aria-expanded={open} disabled={busy}
            onClick={() => { setOpen(!open); setCode(""); setError(""); }}>
            {open ? "收起恢复码设置" : "管理密码恢复码"}
        </button>
        {open && (code ? <div role="status">
            <p>请把恢复码保存到密码管理器。关闭后无法再次查看。</p>
            <code className="recovery-code">{code}</code>
        </div> : <form className="login-form" onSubmit={generate}>
            <p>忘记密码时可以用恢复码重设密码。重新生成会使之前的恢复码失效。</p>
            <label>当前密码<input type="password" name="password" autoComplete="current-password"
                required maxLength={128} disabled={busy} /></label>
            {error && <p className="auth-error" role="alert">{error}</p>}
            <button type="submit" disabled={busy}>{busy ? "正在生成…" : "生成恢复码"}</button>
        </form>)}
    </section>;
}

export function ResetPasswordForm({ onDone, onBack }: { onDone: () => void; onBack: () => void }) {
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);

    async function reset(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        if (data.get("new_password") !== data.get("confirmation")) {
            setError("两次输入的新密码不一致");
            return;
        }
        setBusy(true);
        setError("");
        try {
            const response = await fetch(`${API_BASE_URL}/auth/reset-password`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                cache: "no-store",
                body: JSON.stringify({
                    username: String(data.get("username")).trim(),
                    recovery_code: String(data.get("recovery_code")).trim(),
                    new_password: data.get("new_password"),
                }),
            });
            if (!response.ok) throw new Error(await readError(response));
            onDone();
        } catch (err) {
            setError(err instanceof Error ? err.message : "重设失败，请重试。");
        } finally {
            setBusy(false);
        }
    }

    return <form className="login-form" onSubmit={reset} aria-label="重设密码">
        <p>请输入之前保存的恢复码。</p>
        <label>用户名<input name="username" autoComplete="username" required minLength={3} maxLength={32} /></label>
        <label>恢复码<input name="recovery_code" type="password" autoComplete="off" required maxLength={128} /></label>
        <label>新密码（至少 8 个字符）<input name="new_password" type="password"
            autoComplete="new-password" required minLength={8} maxLength={128} /></label>
        <label>确认新密码<input name="confirmation" type="password" autoComplete="new-password"
            required minLength={8} maxLength={128} /></label>
        {error && <p className="auth-error" role="alert">{error}</p>}
        <button className="auth-primary" type="submit" disabled={busy}>{busy ? "正在保存…" : "重设密码"}</button>
        <button className="auth-link" type="button" disabled={busy} onClick={onBack}>返回登录</button>
    </form>;
}
