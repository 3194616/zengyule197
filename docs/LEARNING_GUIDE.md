# 代码学习路线

这次补充功能后，先沿着一条完整请求阅读，再研究配置与自动检查。修改文件会改变行号，下面使用函数名方便搜索。

## 1. 页面从哪里启动

`index.html` 加载 `src/main.tsx`，入口通过 React 渲染 `AuthApp`。`AuthApp` 先请求 `/auth/me`，再根据结果显示检查状态、登录/注册/找回密码页面，或者学习主界面 `App`。

## 2. 注册与登录

- `src/AuthApp.tsx`：`authMode` 决定显示登录、注册还是找回密码；`handleLogin` 保存后端确认的用户信息。
- `src/RegisterForm.tsx`：检查两次密码一致后发送 `/auth/register`，注册完成返回登录页。
- `src/LoginForm.tsx`：发送 `/auth/login`，再用 `/auth/me` 确认浏览器能携带 Cookie，最后调用父组件传来的 `onLogin`。
- `backend/main.py`：`register_user` 保存密码哈希；`login_user` 创建登录会话并设置 Cookie；`get_current_user` 从 Cookie 识别当前用户。

注册创建的是用户；登录创建的是有过期时间的会话。两者对应不同的数据库表。

## 3. 用户数据隔离

`get_current_user` 返回可信的用户对象。业务接口通过 `Depends(get_current_user)` 获取它，再用 `current_user.id` 筛选或者创建学习内容。

`find_topic_by_id` 同时核对记录编号和用户编号。即使前端改了 URL 中的编号，也不能读取、编辑或删除另一个账号的内容。

`Checkin` 使用用户编号和日期组成联合主键，让不同用户在同一天分别打卡。同一用户同一天只能保留一条记录。

## 4. 一次修改怎样更新页面

`App.tsx` 中的事件处理函数调用 `apiFetch`，请求携带 Cookie。后端核对身份、归属和输入，提交数据库，再返回结果。前端增加 `reloadCount`，列表和统计重新查询。

本次把“加载中”改为根据请求标识推导：当前查询条件与已完成请求不一致时显示加载提示。`ignore` 仍负责丢弃过时请求结果。错误提示旁的重试按钮增加 `reloadCount` 发起新请求。

## 5. 为什么增加环境变量

`src/auth.ts` 从 `VITE_API_BASE_URL` 读取 API 地址；`backend/main.py` 从环境读取数据库、可信来源和 Cookie 配置。`.env.example` 是公开模板，`.env` 保存本机实际值，并由 `.gitignore` 排除。

任何 `VITE_` 前缀变量都会进入浏览器代码，不能用来保存数据库密码。后端默认使用 SQLite；已有 MySQL 配置仍然优先生效。

## 6. 自动检查保护了什么

- `npm run lint`：静态检查 React/TypeScript 源码。
- `npm run build`：类型检查并构建前端产物。
- `python -m unittest discover -s backend`：使用独立内存数据库验证账号隔离、认证、恢复码、数据操作、输入校验和旧数据迁移。
- `.github/workflows/checks.yml`：代码推送到 GitHub 后自动运行上述检查。

GitHub 仓库保存代码；运行前端、后端和数据库是另外的工作。上传源码与网站上线不是同一个步骤。
