import { useState } from "react";

// 甘特图任务的数据形状
interface GanttTask {
    id: number;
    name: string;
    start: string; // 格式 "2026-11-02"
    end: string;
    color: string;
}

// 先用本地假数据，等后端扩展后再换成接口请求
const mockTasks: GanttTask[] = [
    { id: 1, name: "需求调研", start: "2026-11-01", end: "2026-11-04", color: "#3b82f6" },
    { id: 2, name: "原型设计", start: "2026-11-03", end: "2026-11-08", color: "#8b5cf6" },
    { id: 3, name: "前端开发", start: "2026-11-07", end: "2026-11-15", color: "#f97316" },
    { id: 4, name: "后端联调", start: "2026-11-12", end: "2026-11-18", color: "#3b82f6" },
    { id: 5, name: "测试验收", start: "2026-11-16", end: "2026-11-21", color: "#8b5cf6" },
];

const DAY_WIDTH = 40; // 时间轴上每一天占多少像素（要和 CSS 里 .gantt-day 的宽度一致）
const MS_PER_DAY = 24 * 60 * 60 * 1000; // 一天一共多少毫秒

// 计算两个日期相差几天（忽略时分秒，只按"日"对齐）
function diffDays(from: Date, to: Date): number {
    const fromDay = new Date(from.getFullYear(), from.getMonth(), from.getDate());
    const toDay = new Date(to.getFullYear(), to.getMonth(), to.getDate());
    return Math.round((toDay.getTime() - fromDay.getTime()) / MS_PER_DAY);
}

function GanttChart() {
    const today = new Date();
    // 当前显示哪个月：统一存"当月 1 号"这个日期对象
    const [currentMonth, setCurrentMonth] = useState<Date>(
        new Date(today.getFullYear(), today.getMonth(), 1)
    );

    const year = currentMonth.getFullYear();
    const month = currentMonth.getMonth(); // 注意：JS 里月份从 0 开始（0 = 一月）

    // 当月一共几天："下个月的第 0 天"就是"当月最后一天"
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const monthEnd = new Date(year, month + 1, 0);

    // 表头刻度：[1, 2, ..., daysInMonth]
    const dayNumbers: number[] = [];
    for (let d = 1; d <= daysInMonth; d++) {
        dayNumbers.push(d);
    }

    // 今天是否落在当前显示的月份里（用于表头高亮）
    const isTodayInView =
        today.getFullYear() === year && today.getMonth() === month;

    function goPrevMonth() {
        setCurrentMonth(new Date(year, month - 1, 1));
    }

    function goNextMonth() {
        setCurrentMonth(new Date(year, month + 1, 1));
    }

    function goToday() {
        setCurrentMonth(new Date(today.getFullYear(), today.getMonth(), 1));
    }

    return (
        <div className="gantt">
            {/* 工具栏：月份切换 */}
            <div className="gantt-toolbar">
                <button type="button" onClick={goPrevMonth}>← 上月</button>
                <button type="button" onClick={goToday}>今天</button>
                <button type="button" onClick={goNextMonth}>下月 →</button>
                <span className="gantt-title">{year} 年 {month + 1} 月</span>
            </div>

            {/* 主体：天数多时横向滚动 */}
            <div className="gantt-body">
                {/* 表头：任务名列 + 日期刻度 */}
                <div className="gantt-header">
                    <div className="gantt-name-col">任务名称</div>
                    <div className="gantt-days">
                        {dayNumbers.map((d) => (
                            <div
                                key={d}
                                className={`gantt-day${isTodayInView && d === today.getDate() ? " today" : ""}`}
                            >
                                {d}
                            </div>
                        ))}
                    </div>
                </div>

                {/* 任务行 */}
                {mockTasks.map((task) => {
                    // 拼 "T00:00:00" 让浏览器按本地时间解析，避免时区偏移
                    const start = new Date(task.start + "T00:00:00");
                    const end = new Date(task.end + "T00:00:00");

                    // 任务时间段和当前月没有交集：这一行不画条形
                    const hasOverlap = start <= monthEnd && end >= currentMonth;
                    // 有交集时，把起止日期裁剪到当月范围内再算位置
                    const barStart = start < currentMonth ? currentMonth : start;
                    const barEnd = end > monthEnd ? monthEnd : end;

                    // 条形左边距 = 距离月首几天 × 每天宽度
                    const offsetDays = diffDays(currentMonth, barStart);
                    // 条形宽度 = 持续天数（含首尾两天）× 每天宽度
                    const durationDays = diffDays(barStart, barEnd) + 1;

                    return (
                        <div key={task.id} className="gantt-row">
                            <div className="gantt-name-col">{task.name}</div>
                            <div className="gantt-track">
                                {hasOverlap && (
                                    <div
                                        className="gantt-bar"
                                        style={{
                                            left: offsetDays * DAY_WIDTH,
                                            width: durationDays * DAY_WIDTH,
                                            background: task.color,
                                        }}
                                    >
                                        {task.name}
                                    </div>
                                )}
                            </div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

export default GanttChart;