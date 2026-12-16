import { apiFetch } from "./api";
import { useState } from "react";
//对应后端返回的JSON数据
interface TodayCheckinData{
    checkin_date:string;
    checked_in:boolean;
}
function TodayCheckin(){
    const [checkin,setCheckin] = useState<TodayCheckinData | null>(null);
    const [isLoading,setIsLoading] = useState(false);
    const [error,setError] = useState("");
    const [isSubmitting,setIsSubmitting] = useState(false);
async function handleQueryCheckin():Promise<void>{
        setIsLoading(true);
        setError("");
        setCheckin(null);
        try{
            const response = await apiFetch(
                "/checkins/today"
            );
            if (!response.ok){
                throw new Error("查询失败,请稍后重试");
            }
            const data: TodayCheckinData = await response.json();
            setCheckin(data);
        }catch (error){
            setError(
                error instanceof Error
                ? error.message
                :"查询失败，请稍后重试"
            );
        }finally{
            setIsLoading(false);
            }
            
        }
    async function handleCompleteCheckin(): Promise<void> {
        setIsSubmitting(true);
        setError("");

        try {
            const response = await apiFetch(
                "/checkins/today",
                {
                    method: "POST",
                }
            );

            if (!response.ok) {
                throw new Error("打卡失败，请稍后重试");
            }

            const data: TodayCheckinData = await response.json();
            setCheckin(data);
        } catch (error) {
            setError(
                error instanceof Error
                    ? error.message
                    : "打卡失败，请稍后重试"
            );
        } finally {
            setIsSubmitting(false);
        }
    }
 return (
        <section className="today-checkin" aria-labelledby="today-checkin-title">
            <h2 id="today-checkin-title">今日打卡</h2>
            <div className="checkin-actions">
                <button
                    type="button"
                    onClick={handleQueryCheckin}
                    disabled={isLoading || isSubmitting}
                >
                    {isLoading ? "查询中..." : "查询今日打卡状态"}
                </button>

                <button
                    type="button"
                    onClick={handleCompleteCheckin}
                    disabled={
                        isLoading ||
                        isSubmitting ||
                        checkin?.checked_in === true
                    }
                >
                    {isSubmitting
                        ? "正在打卡..."
                        : checkin?.checked_in
                        ? "今日已打卡"
                        : "完成今日打卡"}
                </button>
            </div>

            <p className="checkin-result" role="status">
                {isLoading
                    ? "正在查询..."
                    : isSubmitting
                    ? "正在保存打卡记录..."
                    : checkin
                    ? `${checkin.checkin_date}：${
                          checkin.checked_in
                              ? "今日已打卡"
                              : "今日尚未打卡"
                      }`
                    : !error
                    ? "可以查询今日状态，或直接完成打卡。"
                    : ""}
            </p>

            {error && <p role="alert">{error}</p>}
        </section>
    );
}

export default TodayCheckin;
    

