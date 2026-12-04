"""Seed demo data so reviewers can explore the app immediately.

    python -m app.seed

Idempotent: does nothing if any user already exists. Every demo account uses
the password ``Password123``.
"""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select

from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models import ActivityLog, Project, ProjectMember, Task, TaskPriority, TaskStatus, User

logger = get_logger("app.seed")

DEMO_PASSWORD = "Password123"


def seed() -> bool:
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            logger.info("Database already contains users - skipping demo seed")
            return False

        hashed = hash_password(DEMO_PASSWORD)
        alice = User(name="Alice Johnson", email="alice@arth.dev", hashed_password=hashed)
        bob = User(name="Bob Smith", email="bob@arth.dev", hashed_password=hashed)
        carol = User(name="Carol Davis", email="carol@arth.dev", hashed_password=hashed)
        db.add_all([alice, bob, carol])
        db.flush()

        website = Project(name="Website Redesign", owner_id=alice.id,
                          description="Refresh the marketing site with the new brand and improve conversion.")
        mobile = Project(name="Mobile App Launch", owner_id=bob.id,
                         description="Ship v1 of the iOS and Android apps.")
        research = Project(name="Customer Research", owner_id=alice.id,
                           description="Interview 20 customers about onboarding.")
        db.add_all([website, mobile, research])
        db.flush()

        db.add_all([
            ProjectMember(project_id=website.id, user_id=alice.id),
            ProjectMember(project_id=website.id, user_id=bob.id),
            ProjectMember(project_id=website.id, user_id=carol.id),
            ProjectMember(project_id=mobile.id, user_id=bob.id),
            ProjectMember(project_id=mobile.id, user_id=alice.id),
            ProjectMember(project_id=research.id, user_id=alice.id),
        ])

        today = date.today()
        T, P, S = Task, TaskPriority, TaskStatus
        tasks = [
            T(project_id=website.id, title="Audit current site analytics", creator_id=alice.id, assignee_id=alice.id,
              description="Pull 90-day funnel data and identify the biggest drop-offs.", priority=P.HIGH,
              status=S.COMPLETED, due_date=today - timedelta(days=5), completed_at=datetime.now(UTC)),
            T(project_id=website.id, title="Design new homepage hero", creator_id=alice.id, assignee_id=carol.id,
              description="Three variations using the new brand palette.", priority=P.HIGH,
              status=S.IN_PROGRESS, due_date=today + timedelta(days=3)),
            T(project_id=website.id, title="Migrate blog to headless CMS", creator_id=bob.id, assignee_id=bob.id,
              description="Export posts, map fields, set up redirects.", priority=P.MEDIUM,
              status=S.IN_PROGRESS, due_date=today - timedelta(days=1)),
            T(project_id=website.id, title="Write copy for pricing page", creator_id=carol.id,
              priority=P.MEDIUM, status=S.TODO, due_date=today + timedelta(days=10)),
            T(project_id=website.id, title="Set up A/B testing tool", creator_id=alice.id,
              description="Evaluate options and integrate the chosen one.", priority=P.LOW, status=S.TODO),
            T(project_id=mobile.id, title="Finalize app store screenshots", creator_id=bob.id, assignee_id=alice.id,
              description="6.7\" and 5.5\" iPhone plus Android phone sizes.", priority=P.MEDIUM,
              status=S.TODO, due_date=today + timedelta(days=7)),
            T(project_id=mobile.id, title="Fix crash on Android 12 login", creator_id=bob.id, assignee_id=bob.id,
              description="Reproduced on Pixel 6; stack trace in the bug tracker.", priority=P.HIGH,
              status=S.IN_PROGRESS, due_date=today + timedelta(days=1)),
            T(project_id=mobile.id, title="Beta feedback triage", creator_id=bob.id, assignee_id=bob.id,
              description="Group TestFlight feedback into themes.", priority=P.LOW, status=S.COMPLETED,
              due_date=today - timedelta(days=2), completed_at=datetime.now(UTC)),
            T(project_id=research.id, title="Draft interview script", creator_id=alice.id, assignee_id=alice.id,
              description="Focus on the first 10 minutes after sign-up.", priority=P.MEDIUM,
              status=S.TODO, due_date=today + timedelta(days=4)),
        ]
        db.add_all(tasks)
        db.flush()

        for project in (website, mobile, research):
            db.add(ActivityLog(project_id=project.id, actor_id=project.owner_id, action="project_created",
                               details={"name": project.name}))
        for task in tasks:
            db.add(ActivityLog(project_id=task.project_id, actor_id=task.creator_id, action="task_created",
                               task_id=task.id, details={"title": task.title}))

        db.commit()
        logger.info("Seeded demo data: 3 users (password %s), 3 projects, %d tasks", DEMO_PASSWORD, len(tasks))
        return True


if __name__ == "__main__":
    configure_logging()
    seed()
