## Codebase Map

This project is a Flask app with a clean split between the app factory, ORM models, HTTP routes, and business-logic services. The routes mostly validate request data and delegate to service functions, while the services do the actual database work.

### Main Files

- `app.py` sets up the Flask application, configures SQLAlchemy, registers the blueprints, and creates the database tables at startup.
- `models.py` defines the full data model: users, songs, playlists, ratings, listening events, notifications, tags, and the association tables that support friendships, song tags, and ordered playlist entries.
- `routes/songs.py` exposes endpoints for searching songs, getting a song by ID, rating a song, and recording a listen.
- `routes/playlists.py` exposes playlist creation, playlist details, playlist songs, and adding a song to a playlist.
- `routes/users.py` exposes user profile data, listening streaks, notifications, and marking notifications as read.
- `routes/feed.py` exposes the social feed endpoints for friends listening now and recent activity.
- `services/search_service.py` contains song search and single-song lookup logic.
- `services/streak_service.py` records listening events and updates each user’s streak.
- `services/feed_service.py` builds the friends-listening-now feed and the broader activity feed.
- `services/playlist_service.py` creates playlists and returns playlist metadata and ordered songs.
- `services/notification_service.py` creates notifications, adds songs to playlists, records ratings, and retrieves or marks notifications as read.
- `tests/` contains focused tests for playlists, search, and streak behavior.

### Example Data Flow: Adding a Song to a Playlist

1. A client sends `POST /playlists/<playlist_id>/songs` in `routes/playlists.py` with `song_id` and `added_by`.
2. The route validates the payload and calls `services.notification_service.add_to_playlist()`.
3. That service loads the `Song`, `User`, and `Playlist` records from the database.
4. If the song is not already in the playlist, it appends the song to `playlist.songs` and commits the change.
5. If the person who added the song is not the original sharer, the service creates a `Notification` for the sharer with a message about the playlist add.
6. The notification can later be retrieved through `GET /users/<user_id>/notifications` in `routes/users.py`.

### Organization Patterns

- Routes stay thin: they handle request parsing, validation, and JSON responses, but avoid direct business rules.
- Services own the app behavior: they query the ORM, enforce rules, and return model objects or dictionaries.
- Models define reusable `to_dict()` methods, so routes and services can serialize data consistently.
- The code is grouped by feature area instead of by technical layer alone, which makes it easy to trace one user action through route, service, and model.
- Many relations are modeled with SQLAlchemy association tables, especially friendships, tags, and playlist ordering.
