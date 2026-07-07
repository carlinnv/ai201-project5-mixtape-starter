"""
tests/test_feed.py — Mixtape

Tests for friends listening-now feed logic.
"""

import pytest
from datetime import datetime, timedelta, timezone
from app import create_app, db
from models import User, Song, ListeningEvent
from services.feed_service import get_friends_listening_now


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def feed_seed(app):
    """Create a user, two friends, and listening events for feed tests."""
    with app.app_context():
        now = datetime.now(timezone.utc)

        viewer = User(username="viewer", email="viewer@example.com")
        friend_today = User(username="friend_today", email="friend_today@example.com")
        friend_yesterday = User(username="friend_yesterday", email="friend_yesterday@example.com")
        db.session.add_all([viewer, friend_today, friend_yesterday])
        db.session.flush()

        # Friendships are directional in this relation, so append from viewer side.
        viewer.friends.append(friend_today)
        viewer.friends.append(friend_yesterday)

        song_a = Song(title="Now Track", artist="Artist A", shared_by=viewer.id)
        song_b = Song(title="Earlier Track", artist="Artist B", shared_by=viewer.id)
        song_c = Song(title="Yesterday Track", artist="Artist C", shared_by=viewer.id)
        db.session.add_all([song_a, song_b, song_c])
        db.session.flush()

        # Two listens today from same friend; service should keep only the most recent one.
        db.session.add(
            ListeningEvent(
                user_id=friend_today.id,
                song_id=song_b.id,
                listened_at=now - timedelta(hours=2),
            )
        )
        db.session.add(
            ListeningEvent(
                user_id=friend_today.id,
                song_id=song_a.id,
                listened_at=now - timedelta(minutes=10),
            )
        )

        # Explicitly from yesterday; should not appear in listening-now.
        db.session.add(
            ListeningEvent(
                user_id=friend_yesterday.id,
                song_id=song_c.id,
                listened_at=now - timedelta(days=1, minutes=5),
            )
        )

        db.session.commit()
        yield {
            "viewer_id": viewer.id,
            "friend_today_id": friend_today.id,
            "friend_yesterday_id": friend_yesterday.id,
        }


def test_listening_now_excludes_yesterday_events(app, feed_seed):
    """Friends with listens from yesterday should not be in listening-now."""
    with app.app_context():
        feed = get_friends_listening_now(feed_seed["viewer_id"])
        friend_ids = [entry["friend"]["id"] for entry in feed]

        assert feed_seed["friend_yesterday_id"] not in friend_ids
        assert feed_seed["friend_today_id"] in friend_ids


def test_listening_now_shows_latest_song_per_friend(app, feed_seed):
    """When a friend listened multiple times today, keep only the latest song."""
    with app.app_context():
        feed = get_friends_listening_now(feed_seed["viewer_id"])

        assert len(feed) == 1
        assert feed[0]["friend"]["id"] == feed_seed["friend_today_id"]
        assert feed[0]["song"]["title"] == "Now Track"
