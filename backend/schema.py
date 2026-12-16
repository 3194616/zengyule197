"""兼容原练习数据库的增量升级：保留旧记录，不猜测数据归属。"""

from sqlalchemy import inspect, text


def initialize_schema(engine, metadata):
    # create_all 只创建缺失的表，不会自动给旧表补列。
    metadata.create_all(engine)
    columns = {column["name"] for column in inspect(engine).get_columns("topics")}
    if "user_id" not in columns:
        with engine.begin() as connection:
            if engine.dialect.name == "sqlite":
                connection.execute(text(
                    "ALTER TABLE topics ADD COLUMN user_id INTEGER REFERENCES users(id)"
                ))
            elif engine.dialect.name in {"mysql", "mariadb"}:
                connection.execute(text(
                    "ALTER TABLE topics ADD COLUMN user_id INTEGER NULL, "
                    "ADD CONSTRAINT fk_topics_user_id FOREIGN KEY (user_id) REFERENCES users(id)"
                ))
            else:
                raise RuntimeError("旧数据库自动升级目前支持 MySQL 和 SQLite")
    # 旧数据的 user_id 保持 NULL，接口不会把这些数据分给任何账号。
    owner_index = next(
        index for index in metadata.tables["topics"].indexes
        if index.name == "ix_topics_user_id"
    )
    owner_index.create(engine, checkfirst=True)
