# 学习打卡 · 个人学习追踪

一个使用 React、TypeScript、FastAPI 和 SQLAlchemy 构建的全栈学习追踪应用。用户可以注册和登录，管理自己的学习内容、记录每日打卡，并查看个人学习统计。后端根据登录会话识别用户，所有学习数据都按用户 ID 查询和保存。

## 界面预览

截图使用独立演示账号和示例数据；不是内置账号。

![学习内容、进度统计和每日打卡](docs/images/dashboard.png)

<details>
<summary>查看登录页和手机布局</summary>

![登录页面](docs/images/login.png)

<img src="docs/images/mobile.png" width="320" alt="手机端学习内容页面" />

</details>

## 功能

- 注册、登录、退出登录；使用安全哈希保存密码，并使用 HttpOnly Cookie 维持会话。
- 通过恢复码重设密码；重设后撤销该用户的旧登录会话。
- 新增、搜索、筛选、编辑、删除学习内容，循环切换学习状态。
- 每日打卡和个人完成进度统计。
- 多用户数据隔离；旧数据库中的无归属记录默认对账号隐藏。
- SQLite 开箱即用，也支持 MySQL。
- 注册时确认密码、标题长度校验、未开始筛选、请求失败重试和提交期间的按钮禁用。

## 技术栈

- 前端：React 19、TypeScript、Vite
- 后端：Python、FastAPI、SQLAlchemy
- 数据库：SQLite（默认）或 MySQL

## 本地运行

需要安装 Node.js 22.12+（本地验证使用 Node.js 24）、npm 和 Python 3.11 或更高版本。在项目根目录打开 PowerShell：

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
npm ci
```

先启动后端：

```powershell
python -m uvicorn backend.main:app --reload
```

再打开另一个终端，进入项目目录并启动前端：

```powershell
npm run dev -- --host 127.0.0.1
```

浏览器打开 <http://127.0.0.1:5173>。后端健康检查地址是 <http://127.0.0.1:8000/health>，交互式 API 文档是 <http://127.0.0.1:8000/docs>。首次运行会在项目目录创建 `learning_tracker.db`。

在登录页面点击“没有账号？注册”，创建账号后登录。首次登录建议展开“管理密码恢复码”，输入当前密码生成恢复码，并自行妥善保存；忘记密码后可在登录页使用该码重设密码。项目没有内置共享账号，也不提供邮件或短信找回密码。

如果 PowerShell 不允许运行虚拟环境激活脚本，可以不激活环境，直接使用：

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

## 数据库配置

已有本机 MySQL 学习记录时，请继续使用原来的数据库配置。不要直接用模板中的 SQLite 地址覆盖 MySQL：切换数据库会显示另一套空数据，并不会自动搬迁原记录。`DATABASE_URL` 的优先级高于 `MYSQL_PASSWORD`。

默认连接 `.env` 中的 SQLite 配置，适合本地开发。已有 MySQL 数据库时，将 `DATABASE_URL` 改为完整连接地址，例如：

```dotenv
DATABASE_URL=mysql+pymysql://root:数据库密码@127.0.0.1:3306/learning_tracker?charset=utf8mb4
```

也可以不设置 `DATABASE_URL`，改为配置 `MYSQL_PASSWORD`，后端会连接本机 `learning_tracker` 数据库。若密码包含特殊字符，优先使用正确 URL 编码后的 `DATABASE_URL`。

旧学习内容和旧 `checkins` 表会保留。由于旧数据没有用户归属，系统不会猜测它们属于哪个账号；只有确认全部旧数据都属于某一个账号时，才运行导入工具：

```powershell
python -m backend.assign_legacy_data --username 实际用户名
python -m backend.assign_legacy_data --username 实际用户名 --apply
```

第一条命令只预览待导入数量；第二条会先备份再分配数据。备份位于用户主目录的 `.learning-tracker/backups`。

## 环境变量

复制 `.env.example` 为 `.env` 后按环境修改：

| 变量 | 用途 |
| --- | --- |
| `DATABASE_URL` | 数据库连接；本地默认 SQLite，也可配置 MySQL |
| `VITE_API_BASE_URL` | 前端访问的后端地址 |
| `TRUSTED_ORIGINS` | 允许的前端来源，多个地址用英文逗号分隔 |
| `COOKIE_SECURE` | HTTPS 部署设为 `true`；本地 HTTP 使用 `false` |
| `COOKIE_SAMESITE` | Cookie 的 SameSite 策略，支持 `lax`、`strict`、`none`；`none` 必须配合 Secure |

部署时必须使用 HTTPS，设置 `COOKIE_SECURE=true`，并将 `TRUSTED_ORIGINS` 和 `VITE_API_BASE_URL` 改为部署域名。浏览器 Cookie 还受站点域名和跨域策略约束；建议让前后端部署在同一站点下，并在部署平台使用持久化数据库或持久化磁盘。不要把真实密码、数据库连接串或 `.env` 提交到 GitHub。

## 检查与测试

前端类型检查、构建和静态检查：

```powershell
npm run build
npm run lint
```

后端测试会使用独立的 SQLite 内存数据库，不会连接你的开发数据库：

```powershell
python -m unittest discover -s backend
```

测试覆盖账号隔离、登录会话、密码恢复、学习内容增删改查、每日打卡和旧数据迁移。

仓库包含 GitHub Actions 配置，推送代码或创建 PR 时会运行前端静态检查、构建和后端测试。本地验证与线上 CI 是不同环节，上传后请在仓库 Actions 页面确认实际运行结果。

## 展示范围与运行限制

这是个人全栈作品，当前以本地运行和小规模演示为目标。GitHub 负责托管源代码，上传仓库不会自动启动 Python 后端，也不会自动发布在线应用；GitHub Pages 不能运行这个后端。

公网长期运行还需要配置 HTTPS、持久化数据库、备份及认证接口限流。当前没有邮件服务、短信服务或共享演示账号。恢复码需要在忘记密码之前生成；丢失密码和恢复码时，页面无法自动恢复账号。

不要上传 `.env`、`.venv`、数据库文件或包含真实个人信息的截图。此项目的 `.gitignore` 已排除本地配置、数据库、临时输出及无关练习文件。

## 项目结构

```text
src/                  React 页面和组件
backend/main.py       FastAPI 接口、数据模型和认证
backend/schema.py     旧数据库结构的增量升级
backend/test_*.py     后端自动化测试
public/               静态资源
docs/                 运行说明、代码学习路线与演示截图
```

后续阅读代码可参考 [代码学习路线](docs/LEARNING_GUIDE.md)，按浏览器入口、认证、数据隔离和业务请求的顺序理解。
