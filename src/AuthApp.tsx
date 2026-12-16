import { useEffect, useState } from "react";
import App from "./App";
import LoginForm from "./LoginForm";
import RegisterForm from "./RegisterForm";
import { ResetPasswordForm } from "./PasswordRecovery";
import { API_BASE_URL, readAuthUser, type AuthUser } from "./auth";
import "./Auth.css";
import { resetSessionRequests, SESSION_EXPIRED_EVENT } from "./api";

// 同一浏览器的标签页共享登录 Cookie，用通知提醒其他页面重新确认账号。
const AUTH_CHANGE_KEY = "study-auth-change";

function notifyOtherTabs() {
    try {
        localStorage.setItem(AUTH_CHANGE_KEY, crypto.randomUUID());
    } catch {
        // 浏览器禁用本地存储时，本页仍能正常登录和退出。
    }
}

// 在入口决定显示登录页面还是学习系统，未登录时不挂载学习组件。
export default function AuthApp() {
    const [user, setUser] = useState<AuthUser | null>(null);
    const [isChecking, setIsChecking] = useState(true);
    const [checkError, setCheckError] = useState("");
    const [retryCount, setRetryCount] = useState(0);
    const [isLoggingOut, setIsLoggingOut] = useState(false);
    const [logoutError, setLogoutError] = useState("");
    const [notice, setNotice] = useState("");
    const [authMode, setAuthMode] = useState<"login" | "register" | "reset">("login");

    useEffect(() => {
        function handleOtherTab(event: StorageEvent) {
            if (event.key !== AUTH_CHANGE_KEY) return;
            resetSessionRequests();
            setUser(null);
            setCheckError("");
            setLogoutError("");
            setNotice("");
            setAuthMode("login");
            setIsChecking(true);
            setRetryCount(count => count + 1);
        }
        function handleSessionExpired() {
            resetSessionRequests();
            setUser(null);
            setLogoutError("");
            setNotice("登录已失效，请重新登录。");
            setAuthMode("login");
        }
        window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
        window.addEventListener("storage", handleOtherTab);
        return () => {
            window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
            window.removeEventListener("storage", handleOtherTab);
        };
    }, []);

    useEffect(() => {
        let ignore = false;
        async function checkSession() {
            try {
                const response = await fetch(`${API_BASE_URL}/auth/me`, {
                    credentials: "include",
                    cache: "no-store",
                });
                if (response.status === 401) {
                    if (!ignore) setUser(null);
                    return;
                }
                if (!response.ok) throw new Error("暂时无法确认登录状态，请重试");
                const currentUser = await readAuthUser(response);
                if (!ignore) setUser(currentUser);
            } catch {
                if (!ignore) setCheckError("无法确认登录状态，请检查后端服务后重试。");
            } finally {
                if (!ignore) setIsChecking(false);
            }
        }
        void checkSession();
        return () => { ignore = true; };
    }, [retryCount]);
    function handleLogin(userInfo: AuthUser) {
        resetSessionRequests();
        setNotice("");
        setLogoutError("");
        setUser(userInfo);
        setAuthMode("login");
        notifyOtherTabs();
    }

    async function handleLogout() {
        if (isLoggingOut) 
            return;
        setIsLoggingOut(true);
        setLogoutError("");
        try {
            const response = await fetch(`${API_BASE_URL}/auth/logout`, {
                method: "POST",
                credentials: "include",
            });
            if (!response.ok) throw new Error("退出登录失败，请稍后重试");
            resetSessionRequests();
            setUser(null);
            setNotice("已退出登录，请登录后继续学习。");
            notifyOtherTabs();
        } catch {
            setLogoutError("退出登录失败，请检查网络或后端服务后重试。");
        } finally {
            setIsLoggingOut(false);
        }
    }

    if (isChecking || checkError) {
        return (
            <main className="auth-page">
                <section className="auth-card" aria-labelledby="auth-title">
                    <h1 id="auth-title">学习打卡</h1>
                    {isChecking ? <p role="status">正在确认登录状态...</p> : (
                        <>
                            <p role="alert">{checkError}</p>
                            <button className="auth-primary" type="button" onClick={() => {
                                setCheckError("");
                                setIsChecking(true);
                                setRetryCount((count) => count + 1);
                            }}>重新连接</button>
                        </>
                    )}
                </section>
            </main>
        );
    }

    if (user === null) {
        return (
            <main className="auth-page">
                <section className="auth-card" aria-labelledby="auth-title">
                    <span className="auth-brand" aria-hidden="true">✓</span>
                    <h1 id="auth-title">{authMode === "reset" ? "找回密码" : authMode === "register" ? "创建账号" : "欢迎回来"}</h1>
                    {authMode === "register" ? <>
                        <p className="auth-intro">创建你的账号，开始记录学习进度。</p>
                        <RegisterForm onBack={() => setAuthMode("login")} onRegistered={() => {
                            setAuthMode("login");
                            setNotice("注册成功，请使用新账号登录。建议登录后生成并保存密码恢复码。");
                        }} />
                    </> : authMode === "reset" ? <ResetPasswordForm onBack={() => setAuthMode("login")} onDone={() => {
                        setAuthMode("login");
                        setNotice("密码已重设，请用新密码登录。登录后可以生成新的恢复码。");
                        notifyOtherTabs();
                    }} /> : <>
                    <p className="auth-intro">登录学习打卡，继续记录你的每一次进步。</p>
                    {notice && <p className="auth-notice" role="status">{notice}</p>}
                    <LoginForm onLogin={handleLogin} />
                    <div className="auth-actions">
                        <button type="button" className="auth-link" onClick={() => { setNotice(""); setAuthMode("register"); }}>没有账号？注册</button>
                        <button type="button" className="auth-link" onClick={() => { setNotice(""); setAuthMode("reset"); }}>忘记密码？</button>
                    </div>
                    </>}
                </section>
            </main>
        );
    }

    return <App
        key={user.id}
        username={user.username}
        onLogout={() => { void handleLogout(); }}
        isLoggingOut={isLoggingOut}
        logoutError={logoutError}
    />;
}
