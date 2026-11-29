from sqlalchemy import Integer, create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, declarative_base
from config.settings import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def init_db():
    from database import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    if not inspect(engine).has_table("interview_sessions"):
        return

    existing_columns = {
        column["name"]
        for column in inspect(engine).get_columns("interview_sessions")
    }
    migrations = {
        "years_experience": "FLOAT NOT NULL DEFAULT 0",
        "skills_json": "TEXT NOT NULL DEFAULT '[]'",
        "max_questions": "INTEGER NOT NULL DEFAULT 5",
        "status": "VARCHAR(32) NOT NULL DEFAULT 'legacy'",
    }
    with engine.begin() as connection:
        for name, declaration in migrations.items():
            if name not in existing_columns:
                connection.execute(
                    text(
                        f"ALTER TABLE interview_sessions "
                        f"ADD COLUMN {name} {declaration}"
                    )
                )
    if "years_experience" in existing_columns and engine.dialect.name == "postgresql":
        experience_column = next(
            column
            for column in inspect(engine).get_columns("interview_sessions")
            if column["name"] == "years_experience"
        )
        if isinstance(experience_column["type"], Integer):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE interview_sessions "
                        "ALTER COLUMN years_experience TYPE FLOAT "
                        "USING years_experience::FLOAT"
                    )
                )
