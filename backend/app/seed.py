"""MOCK DATA ONLY. Fictional posts so the feed isn't empty before real connectors exist.
Every item is stored with is_mock=True and shown with a MOCK label in the UI."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ContentItem
from app.schemas import ContentIn

now = datetime.now(timezone.utc)

MOCK_POSTS = [
    ContentIn(platform="linkedin", author="example_telecom_co", title="Internship: Wireless Communication",
              text="We're hiring summer interns for our 5G research team. Skills: Python, MATLAB, signal "
                   "processing. Apply before 20 January.", published_at=now - timedelta(hours=1)),
    ContentIn(platform="x", author="example_ai_lab", title="New open-source AI agent framework",
              text="Released today: an open-source framework for building reliable AI agents, with evals "
                   "and tool-use benchmarks. Research paper and code linked.", published_at=now - timedelta(minutes=20)),
    ContentIn(platform="instagram", author="friend_a", title="Goa trip",
              text="Three days in Goa with the gang. Beach, sunsets and way too much seafood.",
              published_at=now - timedelta(hours=3)),
    ContentIn(platform="reddit", author="r_MachineLearning_user", title="How do you evaluate LLM agents?",
              text="Discussion: what machine learning evaluation methods work for multi-step LLM agents? "
                   "Top answers compare task success rate, trajectory checks and human review.",
              published_at=now - timedelta(hours=5)),
    ContentIn(platform="instagram", author="daily_quotes_page",
              text="Believe in yourself. Never give up. Success is a mindset. #motivation #hustle",
              published_at=now - timedelta(hours=2)),
    ContentIn(platform="facebook", author="quotes_everyday",
              text="Rise and shine! Dream big, hustle hard, you got this. #mindset",
              published_at=now - timedelta(hours=4)),
    ContentIn(platform="x", author="example_store", text="Flash sale! Use code SAVE50 for 50% off. Buy now, limited offer.",
              published_at=now - timedelta(hours=6)),
    ContentIn(platform="youtube", author="example_tech_channel", title="NIT hackathon 2027 announced",
              text="National student hackathon announced: teams of 2-4, register before 15 February. "
                   "Prize pool and mentorship from industry.", published_at=now - timedelta(hours=8)),
    ContentIn(platform="reddit", author="gamer_example", title="Esports tournament this weekend",
              text="Our college gaming club is running a Valorant tournament this weekend. Sign-ups open.",
              published_at=now - timedelta(hours=10)),
]


def seed_if_empty(db: Session) -> int:
    from app.api.routes import ingest

    if db.scalar(select(ContentItem.id).limit(1)):
        return 0
    for p in MOCK_POSTS:
        ingest(db, p, is_mock=True)
    return len(MOCK_POSTS)
