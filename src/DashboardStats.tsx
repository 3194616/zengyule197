import { apiFetch } from "./api";
import { useEffect, useState } from "react";

// 后端返回的数据结构
interface StatsData {
    total: number;
    completed: number;
    in_progress: number;
}

// 父组件传给统计组件的属性
interface DashboardStatsProps {
    reloadCount: number;
    onRetry: () => void;
}

function DashboardStats({ reloadCount, onRetry }: DashboardStatsProps) {
    const [stats, setStats] = useState<StatsData | null>(null);
    const [loadedReloadCount, setLoadedReloadCount] = useState<number | null>(null);
    const [requestError, setRequestError] = useState<{ reloadCount: number; message: string } | null>(null);
    const isLoading = loadedReloadCount !== reloadCount;
    const error = requestError?.reloadCount === reloadCount ? requestError.message : "";

    useEffect(() => {
        let ignore = false;

        apiFetch("/dashboard-stats")
            .then((response) => {
                if (!response.ok) {
                    throw new Error("统计数据读取失败");
                }

                return response.json();
            })
            .then((data: StatsData) => {
                if (!ignore) {
                    setStats(data);
                    setRequestError(null);
                }
            })
            .catch((error: Error) => {
                if (!ignore) {
                    setRequestError({ reloadCount, message: error.message });
                }
            })
            .finally(() => {
                if (!ignore) {
                    setLoadedReloadCount(reloadCount);
                }
            });

        return () => {
            ignore = true;
        };
    }, [reloadCount]);

    if (isLoading) {
        return <p role="status">正在更新学习统计...</p>;
    }

    if (error) {
        return <div role="alert"><p>{error}</p><button type="button" onClick={onRetry}>重试统计</button></div>;
    }

    if (stats === null) {
        return null;
    }

    const completionRate =
        stats.total === 0
            ? 0
            : Math.round((stats.completed / stats.total) * 100);

    return (
        <section className="dashboard-stats" aria-label="学习统计">
            <div className="stats-grid">
                <div className="stat-card">
                    <p>学习内容</p>
                    <strong>{stats.total} 项</strong>
                </div>

                <div className="stat-card">
                    <p>已完成</p>
                    <strong>{stats.completed} 项</strong>
                </div>

                <div className="stat-card">
                    <p>进行中</p>
                    <strong>{stats.in_progress} 项</strong>
                </div>
            </div>

            <div className="study-progress">
                <div className="progress-heading">
                    <h2>学习完成进度</h2>
                    <span>{completionRate}%</span>
                </div>

                <progress
                    className="completion-progress"
                    value={completionRate}
                    max={100}
                    aria-label="学习内容完成比例"
                />

                <p>
                    已完成 {stats.completed} / {stats.total} 项
                </p>
            </div>
        </section>
    );
}

export default DashboardStats;
