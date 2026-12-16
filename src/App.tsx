import {useEffect, useState,type FormEvent, } from "react";
// 引入当前组件的样式
import "./App.css";
import DashboardStats from "./DashboardStats";
import TodayCheckin from "./TodayCheckin";
import { apiFetch } from "./api";
import { RecoverySettings } from "./PasswordRecovery";
//定义TopicList组件可以接收的props
interface TopicListProps{
topics:TopicItem[];
title:string;
onTopicClick:(topic:number) => void;
onDeleteTopic:(topic:TopicItem) => void;
onEditTopic: (topic : TopicItem) => void;
onStatusChange: (topic:TopicItem) => void;
isMutating: boolean;
}
type TopicStatus = "not_started" | "in_progress" | "completed";
interface TopicItem{
    id: number;
    title :string;
    status:TopicStatus
}
const statusLabels: Record<TopicStatus,string> = {
    not_started:"未开始",
    in_progress:"进行中",
    completed:"已完成",
};
// 学习内容列表组件
function TopicsList({topics,title,onTopicClick,onDeleteTopic,onEditTopic,onStatusChange,isMutating,}:TopicListProps) {
    // 列表数据

    // 返回列表 JSX
    return (
        <section>
            {/*显示父组件传来的标题*/}
            <h2>{title}</h2>
            {topics.length === 0 ? (
            // topics 数组为空时显示这段文字
            <p>没有找到匹配的学习内容。</p>
            ) : (
            // topics 数组不为空时显示列表
            <ul className="topic-list">
                {topics.map((topic) => (
                    <li key={topic.id} className="topic-item">
                        <button
                        type="button"
                        className="topic-title"
                        onClick={() => onTopicClick(topic.id)}
                        >
                        {topic.title}
                        </button>
                       <button
                            type="button"
                            className={`topic-status status-${topic.status}`}
                            onClick={() => onStatusChange(topic)}
                            disabled={isMutating}
                            >
                            {statusLabels[topic.status]}
                        </button>
                        <button
                            type = "button"
                            className="topic-action topic-delete"
                         disabled={isMutating}
                            onClick={() => onDeleteTopic(topic)}>
                            删除
                        </button>
                        <button type = "button"
                        className="topic-action topic-edit" disabled={isMutating}
                        onClick={() => onEditTopic(topic)}>编辑</button>
                    </li>
                ))}
            </ul>
)}
        </section>
    );
}

interface AppProps {
    username: string;
    onLogout: () => void;
    isLoggingOut: boolean;
    logoutError: string;
}

// 通过入口的登录检查后，学习页面才会挂载并请求学习数据。
function App({ username, onLogout, isLoggingOut, logoutError }: AppProps) {
    // 显示操作失败的信息，与列表查询错误分开
    const [actionError, setActionError] = useState("");
    const [isMutating, setIsMutating] = useState(false);
    // 定义一个字符串变量
    const learnerName: string = "我的";
    //selectedTopic 保存当前选择的学习内容
    //setSelectedTopic 用来修改selectedTopic
    const [selectedTopicId, setSelectedTopic] =
    useState<number | null>(null);
    //保存搜索框当前输入内容
    const [keyword,setKeyword] = useState<string>("");
    //当前选择的状态筛选条件,默认显示全部
    const [statusFilter,setStatusFilter] = useState<TopicStatus | "all">("all")
    //新增框内容
    const [newTopic,setNewTopic] = useState<string>("")
    // 父组件准备要传给子组件的学习内容
    //后返回的记录列表
    const [topics,setTopics] = useState<TopicItem[]>([])
    // 新增成功后，用它触发列表重新加载
    const [reloadCount, setReloadCount] = useState(0);
    const [loadedRequestKey, setLoadedRequestKey] = useState<string | null>(null);
    const [requestError, setRequestError] = useState<{ key: string; message: string } | null>(null);
    const currentRequestKey = JSON.stringify([keyword, reloadCount]);
    const isLoading = loadedRequestKey !== currentRequestKey;
    const error = requestError?.key === currentRequestKey ? requestError.message : "";
    useEffect(() => {
        // 标记这次请求的结果是否已经过时
        let ignore = false;

        // 根据输入框的内容生成查询参数
        const params = new URLSearchParams({
            keyword: keyword.trim(),
        });

        apiFetch(`/topic-records?${params}`)
            .then((response) => {
            if (!response.ok) {
                throw new Error("学习内容读取失败");
            }

            return response.json();
            })
            .then((data: TopicItem[]) => {
            if (!ignore) {
                setTopics(data);
                setRequestError(null);
            }
            })
            .catch((error: Error) => {
            if (!ignore) {
                setRequestError({ key: currentRequestKey, message: error.message });
            }
            })
            .finally(() => {
            if (!ignore) {
                setLoadedRequestKey(currentRequestKey);
            }
            });

        // 下一次 Effect 执行前，或组件卸载时，忽略本次旧结果，清理函数避免这个多次查询时结果是前面的查询确保是当前的请求
        return () => {
            ignore = true;
        };
        }, [keyword, reloadCount, currentRequestKey]);

function handleTopicClick(topicId:number): void{
    //修改当前选择的学习内容
    setSelectedTopic(topicId);
}
function handleStatusChange(topic: TopicItem): void {
  if (isMutating) return;
  const nextStatusByCurrent: Record<TopicStatus, TopicStatus> = {
    not_started: "in_progress",
    in_progress: "completed",
    completed: "not_started",
  };

  const nextStatus = nextStatusByCurrent[topic.status];

  setActionError("");
  setIsMutating(true);

  apiFetch(`/topic-records/${topic.id}/status`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      status: nextStatus,
    }),
  })
    .then((response) => {
      if (!response.ok) {
        throw new Error("学习状态更新失败");
      }

      return response.json();
    })
    .then(() => {
      setReloadCount((currentCount) => currentCount + 1);
    })
    .catch((error: Error) => {
      setActionError(error.message);
    })
    .finally(() => setIsMutating(false));
}


function handleAddTopic(event:FormEvent<HTMLFormElement>):void{
    //阻止表单自动刷新整个网页
    event.preventDefault();
    if (isMutating) return;
    setActionError("");
    // 删除文字前后的空格
    const trimmedTopic = newTopic.trim();

    // 输入内容为空时，不发送请求
    if (trimmedTopic === "") {
        setActionError("学习内容不能为空");
        return;
    }
    setIsMutating(true);

    // 向 FastAPI 发送新增请求
    apiFetch(`/topic-records`, {
        // 指定使用 POST 方法新增数据
        method: "POST",

        // 告诉后端，请求体使用 JSON 格式
        headers: {
            "Content-Type": "application/json",
        },

        // 创建 JSON 请求体
        body: JSON.stringify({
            title: trimmedTopic,
        }),
    })
        .then((response) => {
            // 后端返回失败状态码时抛出错误
            if (!response.ok) {
                throw new Error("新增学习内容失败");
            }

            // 把响应 JSON 转换成 JavaScript 数据
            return response.json();
        })
        .then(() => {
            setNewTopic("");

  // 标记变化，触发 useEffect 按当前关键词重新查询
            setReloadCount((count) => count + 1);
        })
        .catch((error: Error) => {
            // 暂时先在控制台显示错误
            console.error(error.message);
            setActionError(error.message)

        })
        .finally(() => setIsMutating(false));
        }
function handleDeleteTopic(topic: TopicItem): void {
  if (isMutating) return;
  // 用户取消，就直接结束，不发送请求
  const confirmed = window.confirm(
    `确定删除“${topic.title}”吗？`
  );

  if (!confirmed) {
    return;
  }

  setActionError("");
  setIsMutating(true);

  // 使用被点击记录的真实编号
  apiFetch(`/topic-records/${topic.id}`, {
    method: "DELETE",
  })
    .then((response) => {
        if (!response.ok){
            throw new Error ("删除失败,请稍后重试");
        }
        //新增：如果删除的是当前选中的记录，就清空选择
        setSelectedTopic((currentId) => {
            if (currentId === topic.id) {
                return null;
            }
            return currentId;
        })
        setReloadCount((count) => count + 1);
    })
    .catch((error: Error) => {
      setActionError(error.message);
    })
    .finally(() => setIsMutating(false));
}
function handleEditTopic(topic:TopicItem):void{
    if (isMutating) return;
    const inputTitle = window.prompt("请输入新的学习内容",topic.title);
    if (inputTitle === null){
        return;
    }
    const cleanedTitle = inputTitle.trim();
    //点击确认但没有填写有效内容
    if (cleanedTitle === ""){
        setActionError("学习内容不能为空");
        return;
    }
    if (cleanedTitle.length > 255) {
        setActionError("学习内容不能超过 255 个字符");
        return;
    }
    setActionError("");
    setIsMutating(true);
   apiFetch(`/topic-records/${topic.id}`,{
    method : "PUT",
    headers:{
        "Content-Type" : "application/json",
    },
    body:JSON.stringify({
        title:cleanedTitle,
    }),
})
    .then((response) => {
        if (!response.ok){
            throw new Error("修改失败，请稍后重试");
        }
        //修改成功后重新查询列表
        setReloadCount((count) => count +1);
    })
    .catch((error:Error) => {
        setActionError(error.message);
    })
    .finally(() => setIsMutating(false));
}
const selectedTopic = topics.find((topic) => topic.id === selectedTopicId);
const visibleTopics = topics.filter((topic) => {
    return statusFilter === "all" || topic.status === statusFilter
});
    // 返回页面 JSX
    return (
            <div className="app-layout">
            <aside className="sidebar">
                <a className="sidebar-brand" href="#overview">
                    <span className="brand-icon" aria-hidden="true">✓</span>
                    <span>学习打卡</span>
                </a>

                <nav className="sidebar-nav" aria-label="主导航">
                    <a href="#overview">总览</a>
                    <a href="#learning-content">学习内容</a>
                </nav>

                <p className="sidebar-footer">
                    每天进步一点点
                </p>
            </aside>

            <main className="app" id="overview">
            <header className="app-header">
                <div className="account-bar">
                    <span>当前账号：<strong>{username}</strong></span>
                    <button type="button" onClick={onLogout} disabled={isLoggingOut}>
                        {isLoggingOut ? "正在退出..." : "退出登录"}
                    </button>
                </div>
                {logoutError && <p className="auth-error" role="alert">{logoutError}</p>}
                <RecoverySettings />
                <h1>{learnerName}学习打卡</h1>

                <p>
                    记录每一次进步，让学习看得见。
                </p>
            </header>
            <DashboardStats reloadCount={reloadCount} onRetry={() => setReloadCount(count => count + 1)} />
            <TodayCheckin />
            {/* 显示当前选择的学习内容 */}
            <p>
            当前选择：
            {selectedTopicId === null
                ? "还没有选择学习内容"
                : selectedTopic
                ? selectedTopic.title
                : "当前列表中未找到选中的内容"}
            </p>
            {/* 新增学习内容表单 */}
            <form id="learning-content" className="add-topic-from" onSubmit={handleAddTopic}>
                <input
                    type="text"
                    placeholder="输入新的学习内容"
                    aria-label="新的学习内容"
                    maxLength={255}
                    required
                    disabled={isMutating}
                    value={newTopic}
                    onChange={(event) => {
                        // 保存输入框最新内容
                        setNewTopic(event.target.value);
                    }}
                />

                <button type="submit" disabled={isMutating}>
                    新增内容
                </button>
            </form>
            {/* 使用学习内容列表组件 */}
            {/* 把 topics 数组作为 props 传给 TopicsList */}
            {/*受React状态控制的输入框*/}
            <div className="search-bar"><input
                type="text"
                placeholder="搜索学习内容"
                aria-label="搜索学习内容"
                value={keyword}
                onChange={(event) => setKeyword(event.target.value)}
                />
                {/* 只有输入关键词时，才显示清空按钮 */}
                {keyword !== "" && (
                    <button
                        type="button"
                        onClick={() => setKeyword("")}
                    >
                        清空搜索
                    </button>
                )}
            </div>
            <div className="status-filters" role="group" aria-label="按学习状态筛选">
                <button
                    type="button"
                    className={statusFilter === "all" ? "is-active" : ""}
                    aria-pressed={statusFilter === "all"}
                    onClick={() => setStatusFilter("all")}
                >
                    全部
                </button>

                <button type="button"
                    className={statusFilter === "not_started" ? "is-active" : ""}
                    aria-pressed={statusFilter === "not_started"}
                    onClick={() => setStatusFilter("not_started")}>未开始</button>

                <button
                    type="button"
                    className={statusFilter === "in_progress" ? "is-active" : ""}
                    aria-pressed={statusFilter === "in_progress"}
                    onClick={() => setStatusFilter("in_progress")}
                >
                    进行中
                </button>

                <button
                    type="button"
                    className={statusFilter === "completed" ? "is-active" : ""}
                    aria-pressed={statusFilter === "completed"}
                    onClick={() => setStatusFilter("completed")}
                >
                    已完成
                </button>
            </div>
            {/* 正在请求数据时显示加载提示 */}
            {isLoading && <p>正在加载学习内容...</p>}

            {/* 请求失败时显示错误提示 */}
            {/* 查询失败时显示 */}
            {/* 查询失败时显示 */}
            {error && <div role="alert"><p>{error}</p><button type="button"
                onClick={() => setReloadCount(count => count + 1)}>重试加载</button></div>}

            {/* 删除操作失败时显示 */}
            {actionError && <p role="alert">{actionError}</p>}
            {/* 请求完成且没有错误时，显示学习内容列表 */}
            {!isLoading && !error && (
                <TopicsList
                    title="我的学习内容"
                    topics={visibleTopics}
                    onTopicClick={handleTopicClick}
                    onDeleteTopic={handleDeleteTopic}
                    onEditTopic={handleEditTopic}
                    onStatusChange={handleStatusChange}
                    isMutating={isMutating}
                />
            )}
        </main>
        </div>
    );
}

// 导出 App 组件
export default App;
