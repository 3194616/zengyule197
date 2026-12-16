import os
import hashlib
import secrets
from pathlib import Path
from datetime import date, datetime,timedelta,timezone
from urllib.parse import quote_plus, urlsplit

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from pwdlib import PasswordHash
from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, create_engine, delete, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool
from typing import Literal

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

if __package__:
    from .schema import initialize_schema
else:  # 也支持在 backend 目录运行 uvicorn main:app
    from schema import initialize_schema
def build_database_url() -> str:
    """Build the database URL without putting a password in source code."""
    configured_url = os.getenv("DATABASE_URL")
    if configured_url:
        return configured_url

    password = os.getenv("MYSQL_PASSWORD")
    if not password:
        # 开箱即用的本地开发默认值；部署时建议显式设置持久化数据库 URL。
        return "sqlite:///" + (PROJECT_ROOT / "learning_tracker.db").as_posix()

    return (
        "mysql+pymysql://root:"
        f"{quote_plus(password)}@127.0.0.1:3306/learning_tracker?charset=utf8mb4"
    )


DATABASE_URL = build_database_url()
engine_options = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}
    if make_url(DATABASE_URL).database in {None, "", ":memory:"}:
        engine_options["poolclass"] = StaticPool
engine = create_engine(DATABASE_URL, **engine_options)
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 旧记录允许暂时无归属；新建时必须使用后端确认的 current_user.id。
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20),nullable=False,default="not_started")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )


class Checkin(Base):
    # 旧 checkins 表原样保留；新表允许不同用户在同一天分别打卡。
    __tablename__ = "user_checkins"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)

    checkin_date: Mapped[date] = mapped_column(
        Date,
        primary_key=True,
    )
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    username: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        nullable=False,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
class RecoveryCode(Base):
    __tablename__ = "recovery_codes"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )
class LegacyDataImport(Base):
    """记录旧共享数据已经导入，防止再次分配给另一个账号。"""
    __tablename__ = "legacy_data_imports"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    backup_path: Mapped[str] = mapped_column(String(1024), nullable=False)


initialize_schema(engine, Base.metadata)
app = FastAPI()
DEFAULT_TRUSTED_ORIGINS = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
]
TRUSTED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("TRUSTED_ORIGINS", ",".join(DEFAULT_TRUSTED_ORIGINS)).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=TRUSTED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


class TopicCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class TopicUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
class TopicStatusUpdate(BaseModel):
    status:Literal["not_started","in_progress","completed"]

class TopicItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    status:str

class TopicResponse(BaseModel):
    message: str
    title: str


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/health", tags=["运行状态"])
def health_check(db: Session = Depends(get_db)):
    """供本地检查和部署平台探测服务及数据库连接。"""
    db.execute(select(1))
    return {"status": "ok"}


#创建密码哈希工具
password_hasher = PasswordHash.recommended()
#前端注册时提交的数据
class UserRegister(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=32,
        pattern=r"^[a-zA-Z0-9_]+$",
    )
    password: str = Field(min_length=8, max_length=128)
#注册成功后返回的数据
class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username:str
@app.post("/auth/register", response_model=UserResponse, status_code=201)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db),
):
    # 统一使用小写用户名
    username = user_data.username.lower()

    # 检查用户名是否已被使用
    existing_user = db.scalar(
        select(User).where(User.username == username)
    )

    if existing_user is not None:
        raise HTTPException(status_code=409, detail="用户名已存在")

    # 创建用户，保存密码哈希
    user = User(
        username=username,
        password_hash=password_hasher.hash(user_data.password),
    )

    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        # 处理两个请求同时注册同一个用户名的情况
        existing_user = db.scalar(
            select(User).where(User.username == username)
        )

        if existing_user is not None:
            raise HTTPException(status_code=409, detail="用户名已存在")

        raise

    db.refresh(user)
    return user
#登录凭证保存7天
SESSION_SECONDS = 7 * 24 * 60 *60
COOKIE_NAME = "study_session"
#本地使用HTTP；部署HTTPS时设置COOKIE_SECURE=true
COOKIE_SECURE = os.getenv("COOKIE_SECURE","false").lower() == "true"
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()
if COOKIE_SAMESITE not in {"lax", "strict", "none"}:
    raise RuntimeError("COOKIE_SAMESITE 必须是 lax、strict 或 none")
if COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise RuntimeError("COOKIE_SAMESITE=none 时必须同时设置 COOKIE_SECURE=true")
class UserLogin(BaseModel):
    username: str = Field(min_length=3,max_length=32)
    password: str = Field(min_length=1,max_length=128)
#会话时间统一使用UTC，数据库中存不带时区的UTC时间
def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
#数据库只保存随机凭证的摘要
def hash_token(token:str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
#检查修改登录状态的请求来自我们自己的页面
def check_auth_origin(request: Request):
    origin = request.headers.get("origin")

    if origin is None:
        referer = request.headers.get("referer")
        if referer:
            parsed = urlsplit(referer)
            origin = f"{parsed.scheme}://{parsed.netloc}"

    if origin not in TRUSTED_ORIGINS:
        raise HTTPException(status_code=403, detail="请求来源不允许")
@app.post("/auth/login", response_model=UserResponse)
def login_user(
    user_data: UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    check_auth_origin(request)

    username = user_data.username.lower()
    user = db.scalar(
        select(User).where(User.username == username).with_for_update()
    )

    if user is None:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    if not password_hasher.verify(user_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    # 再次登录时，撤销这个浏览器之前携带的会话
    old_token = request.cookies.get(COOKIE_NAME)
    if old_token:
        old_session = db.get(LoginSession, hash_token(old_token))
        if old_session is not None:
            db.delete(old_session)

    # 每次成功登录都生成一份新的随机凭证
    token = secrets.token_urlsafe(32)
    #在数据库中保存登录过期的时间
    login_session = LoginSession(
        token_hash=hash_token(token),
        user_id=user.id,
        expires_at=utc_now() + timedelta(seconds=SESSION_SECONDS),
    )

    db.add(login_session)
    db.commit()

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"

    return user
def get_current_user(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    response.headers["Cache-Control"] = "no-store"
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        check_auth_origin(request)
    token = request.cookies.get(COOKIE_NAME)

    if not token:
        raise HTTPException(status_code=401, detail="请先登录")

    login_session = db.get(LoginSession, hash_token(token))

    if login_session is None or login_session.expires_at <= utc_now():
        raise HTTPException(status_code=401, detail="登录已失效，请重新登录")

    user = db.get(User, login_session.user_id)

    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在")

    return user


class RecoveryCodeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)


class PasswordResetRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    recovery_code: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


@app.post("/auth/recovery-code")
def generate_recovery_code(
    data: RecoveryCodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # 与密码重置按相同顺序锁定账号，并重新读取当前的密码哈希。
    user = db.get(User, current_user.id, populate_existing=True, with_for_update=True)
    if not password_hasher.verify(data.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")

    code = secrets.token_urlsafe(24)
    db.merge(RecoveryCode(user_id=user.id, code_hash=hash_token(code)))
    db.commit()
    return {"recovery_code": code}


@app.post("/auth/reset-password")
def reset_password(
    data: PasswordResetRequest, request: Request, response: Response,
    db: Session = Depends(get_db),
):
    check_auth_origin(request)
    response.headers["Cache-Control"] = "no-store"
    user = db.scalar(select(User).where(User.username == data.username.lower()).with_for_update())
    invalid = HTTPException(status_code=400, detail="用户名或恢复码不正确，或恢复码已失效")
    if user is None:
        raise invalid

    # 只有匹配到本账号的恢复码才能消耗它。改密码、清除会话在同一次提交中完成。
    consumed = db.execute(delete(RecoveryCode).where(
        RecoveryCode.user_id == user.id,
        RecoveryCode.code_hash == hash_token(data.recovery_code.strip()),
    ))
    if consumed.rowcount != 1:
        raise invalid
    user.password_hash = password_hasher.hash(data.new_password)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.commit()
    return {"message": "密码已重设，请用新密码登录"}


@app.get("/auth/me", response_model=UserResponse)
def get_me(
    response: Response,
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return current_user
@app.post("/auth/logout")
def logout_user(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    check_auth_origin(request)

    token = request.cookies.get(COOKIE_NAME)

    if token:
        login_session = db.get(LoginSession, hash_token(token))

        if login_session is not None:
            db.delete(login_session)
            db.commit()

    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        secure=COOKIE_SECURE,
        httponly=True,
        samesite=COOKIE_SAMESITE,
    )
    response.headers["Cache-Control"] = "no-store"

    return {"message": "已退出登录"}

def find_topic_by_id(topic_id: int, db: Session, user_id: int) -> Topic:
    # 同时匹配记录编号和所属用户，不能仅凭前端传来的 id 查找。
    record = db.scalar(select(Topic).where(Topic.id == topic_id, Topic.user_id == user_id))
    if record is None:
        raise HTTPException(status_code=404, detail="学习内容不存在")
    return record


def clean_title(title: str) -> str:
    cleaned_title = title.strip()
    if cleaned_title == "":
        raise HTTPException(status_code=400, detail="学习内容不能为空")
    return cleaned_title


@app.get("/topic-records/count", response_model=int)
def get_topic_record_count(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.scalar(select(func.count()).select_from(Topic).where(Topic.user_id == current_user.id)) or 0

@app.get("/dashboard-stats", response_model=dict[str, int])
def get_dashboard_stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # 统计当前用户自己的学习内容
    total = db.scalar(
        select(func.count()).select_from(Topic).where(Topic.user_id == current_user.id)
    ) or 0

    # 只统计已完成的学习内容
    completed = db.scalar(
        select(func.count())
        .select_from(Topic)
        .where(Topic.user_id == current_user.id, Topic.status == "completed")
    ) or 0

    # 只统计进行中的学习内容
    in_progress = db.scalar(
        select(func.count())
        .select_from(Topic)
        .where(Topic.user_id == current_user.id, Topic.status == "in_progress")
    ) or 0

    return {
        "total": total,
        "completed": completed,
        "in_progress": in_progress,
    }
@app.get("/topic-records", response_model=list[TopicItem])
def get_topic_records(keyword: str = "", db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    statement = select(Topic).where(Topic.user_id == current_user.id).order_by(Topic.id)
    cleaned_keyword = keyword.strip().lower()
    if cleaned_keyword:
        statement = statement.where(func.lower(Topic.title).contains(cleaned_keyword))
    return list(db.scalars(statement).all())


@app.get("/topic-records/{topic_id}", response_model=TopicItem)
def get_topic_record(topic_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return find_topic_by_id(topic_id, db, current_user.id)


@app.post("/topic-records", response_model=TopicItem, status_code=201)
def create_topic_record(topic: TopicCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    record = Topic(title=clean_title(topic.title), user_id=current_user.id)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@app.put("/topic-records/{topic_id}", response_model=TopicItem)
def update_topic_record(
    topic_id: int, topic: TopicUpdate, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = find_topic_by_id(topic_id, db, current_user.id)
    record.title = clean_title(topic.title)
    db.commit()
    db.refresh(record)
    return record
@app.patch("/topic-records/{topic_id}/status",response_model=TopicItem)
def update_topic_status(
    topic_id:int ,
    topic_status:TopicStatusUpdate,
    db:Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = find_topic_by_id(topic_id, db, current_user.id)
    record.status = topic_status.status
    db.commit()
    db.refresh(record)
    return record

@app.delete("/topic-records/{topic_id}", response_model=TopicItem)
def delete_topic_record(topic_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    record = find_topic_by_id(topic_id, db, current_user.id)
    db.delete(record)
    db.commit()
    return record


# 保留旧的 /topics 接口，避免其他练习代码暂时无法使用。
def get_topic_by_index(topic_index: int, db: Session, user_id: int) -> Topic:
    records = list(db.scalars(select(Topic).where(Topic.user_id == user_id).order_by(Topic.id)).all())
    if topic_index < 0 or topic_index >= len(records):
        raise HTTPException(status_code=404, detail="学习内容不存在")
    return records[topic_index]


@app.get("/topics", response_model=list[str])
def get_topics(keyword: str = "", db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    records = get_topic_records(keyword, db, current_user)
    return [record.title for record in records]


@app.get("/topics/{topic_index}", response_model=str)
def get_topic(topic_index: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_topic_by_index(topic_index, db, current_user.id).title


@app.post("/topics", response_model=TopicResponse, status_code=201)
def create_topic(topic: TopicCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    record = create_topic_record(topic, db, current_user)
    return {"message": "创建成功", "title": record.title}


@app.put("/topics/{topic_index}", response_model=TopicResponse)
def update_topic(topic_index: int, topic: TopicUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    record = get_topic_by_index(topic_index, db, current_user.id)
    record.title = clean_title(topic.title)
    db.commit()
    return {"message": "修改成功", "title": record.title}


@app.delete("/topics/{topic_index}", response_model=TopicResponse)
def delete_topic(topic_index: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    record = get_topic_by_index(topic_index, db, current_user.id)
    title = record.title
    db.delete(record)
    db.commit()
    return {"message": "删除成功", "title": title}
# 返回给前端的今日打卡信息
class TodayCheckinResponse(BaseModel):
    checkin_date: date
    checked_in: bool


# 按北京时间判断今天是哪一天
def get_today() -> date:
    return datetime.now(timezone(timedelta(hours=8))).date()


# 查询今天是否已经打卡
@app.get("/checkins/today", response_model=TodayCheckinResponse)
def get_today_checkin(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    today = get_today()
    record = db.get(Checkin, (current_user.id, today))

    return {
        "checkin_date": today,
        "checked_in": record is not None,
    }


# 完成今日打卡
@app.post("/checkins/today", response_model=TodayCheckinResponse)
def create_today_checkin(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    today = get_today()
    record = db.get(Checkin, (current_user.id, today))

    if record is None:
        record = Checkin(user_id=current_user.id, checkin_date=today)
        db.add(record)

        try:
            db.commit()
        except IntegrityError:
            db.rollback()

            # 如果另一个请求已经完成今日打卡，也视为成功
            if db.get(Checkin, (current_user.id, today)) is None:
                raise

    return {
        "checkin_date": today,
        "checked_in": True,
    }

