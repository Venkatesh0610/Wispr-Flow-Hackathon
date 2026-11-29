import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database.db as database
from database.db import Base
from database.models import InterviewSession
from database.repository import InterviewRepository


class InterviewRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.session_local_patch = patch(
            "database.repository.SessionLocal",
            sessionmaker(bind=self.engine),
        )
        self.session_local_patch.start()
        self.repository = InterviewRepository()
        self.repository.create_or_update_session(
            "test-session",
            "AI Engineer",
            status="active",
        )

    def tearDown(self):
        self.repository.close()
        self.session_local_patch.stop()
        self.engine.dispose()

    def test_events_are_ordered_and_deleted_with_the_session(self):
        first = self.repository.add_event(
            "test-session", "interview_question", "interviewer", "Question"
        )
        second = self.repository.add_event(
            "test-session", "candidate_answer", "candidate", "Answer"
        )

        events = self.repository.get_events("test-session")
        self.assertEqual([event.event_id for event in events], [first.event_id, second.event_id])
        self.assertEqual([event.content for event in events], ["Question", "Answer"])
        self.assertTrue(self.repository.delete_session("test-session"))
        self.assertIsNone(self.repository.get_session("test-session"))
        self.assertEqual(self.repository.get_events("test-session"), [])

    def test_session_listing_is_unbounded_when_no_limit_is_given(self):
        for index in range(65):
            self.repository.create_or_update_session(
                f"session-{index}",
                "Engineer",
                status="completed",
            )

        self.assertEqual(len(self.repository.list_sessions()), 66)


class DatabaseMigrationTests(unittest.TestCase):
    def test_additive_migration_preserves_existing_sessions(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        try:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "CREATE TABLE interview_sessions ("
                        "session_id VARCHAR PRIMARY KEY, role VARCHAR NOT NULL, "
                        "level VARCHAR, language VARCHAR, overall_summary TEXT, "
                        "created_at DATETIME, updated_at DATETIME)"
                    )
                )
                connection.execute(
                    text(
                        "INSERT INTO interview_sessions "
                        "(session_id, role, level, language, overall_summary) "
                        "VALUES ('old-session', 'Engineer', 'Mid-Level', "
                        "'English', '')"
                    )
                )

            with patch.object(database, "engine", engine):
                database.init_db()

            columns = {
                column["name"]
                for column in inspect(engine).get_columns("interview_sessions")
            }
            self.assertTrue(
                {"years_experience", "skills_json", "max_questions", "status"}
                .issubset(columns)
            )
            with engine.connect() as connection:
                row = connection.execute(
                    text(
                        "SELECT years_experience, skills_json, max_questions, status "
                        "FROM interview_sessions WHERE session_id = 'old-session'"
                    )
                ).one()
            self.assertEqual(tuple(row), (0, "[]", 5, "legacy"))

            session_factory = sessionmaker(bind=engine)
            session = session_factory()
            try:
                legacy_session = session.get(InterviewSession, "old-session")
                legacy_session.years_experience = 0.5
                session.commit()
                session.expire_all()
                self.assertEqual(
                    session.get(InterviewSession, "old-session").years_experience,
                    0.5,
                )
            finally:
                session.close()
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
