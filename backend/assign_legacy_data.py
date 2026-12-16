"""由项目管理员明确指定旧共享数据的归属；默认只预览，不修改记录。"""

import argparse
import json
from datetime import date
from pathlib import Path
from uuid import uuid4

from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from backend.main import Checkin, LegacyDataImport, SessionLocal, Topic, User


IMPORT_NAME = "shared-data-v1"
DEFAULT_BACKUP_DIR = Path.home() / ".learning-tracker" / "backups"


def assign_legacy_data(db, username, *, apply=False, backup_dir=DEFAULT_BACKUP_DIR):
    user = db.scalar(select(User).where(User.username == username.lower()))
    if user is None:
        raise ValueError("账号不存在，请先注册要接收旧数据的账号。")
    previous = db.get(LegacyDataImport, IMPORT_NAME)
    if previous is not None:
        return {"status": "already_imported", "user_id": previous.user_id,
                "backup": previous.backup_path}

    statement = select(Topic).where(Topic.user_id.is_(None)).order_by(Topic.id)
    if apply:
        statement = statement.with_for_update()
    topics = list(db.scalars(statement))
    dates = []
    if inspect(db.connection()).has_table("checkins"):
        for value in db.scalars(text("SELECT checkin_date FROM checkins")):
            dates.append(value if isinstance(value, date) else date.fromisoformat(value))

    result = {"status": "preview", "username": user.username, "user_id": user.id,
              "topics": len(topics), "checkins": len(dates)}
    if not apply or not (topics or dates):
        return result

    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = (backup_dir / f"legacy-{uuid4().hex}.json").resolve()
    # 唯一主键保证同一批旧数据只能导入一次；失败时随整个事务一起回滚。
    db.add(LegacyDataImport(name=IMPORT_NAME, user_id=user.id, backup_path=str(backup_path)))
    try:
        db.flush()
        backup = {
            "target_user_id": user.id, "target_username": user.username,
            "topics": [{column.name: getattr(topic, column.name)
                        for column in Topic.__table__.columns} for topic in topics],
            "checkins": dates,
        }
        # 先写备份，再提交。备份不包含密码或登录凭证。
        with backup_path.open("x", encoding="utf-8") as file:
            json.dump(backup, file, ensure_ascii=False, indent=2, default=str)
        for topic in topics:
            topic.user_id = user.id
        for checkin_date in dates:
            if db.get(Checkin, (user.id, checkin_date)) is None:
                db.add(Checkin(user_id=user.id, checkin_date=checkin_date))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {**result, "status": "imported", "backup": str(backup_path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True, help="接收全部旧共享数据的已有账号")
    parser.add_argument("--apply", action="store_true", help="实际导入；不填写则只预览")
    args = parser.parse_args()
    with SessionLocal() as db:
        try:
            result = assign_legacy_data(db, args.username, apply=args.apply)
        except (ValueError, IntegrityError) as error:
            message = str(error) if isinstance(error, ValueError) else "导入冲突，已回滚，请重新预览。"
            parser.exit(1, message + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
