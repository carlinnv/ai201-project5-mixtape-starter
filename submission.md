## AI Usage
I used AI for tracing the data flow. I prompted Copilot for the function calls that each issue would go through in order to achieve my result. I also used it to explain some of the code in the services folder. s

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


## Reproducing Issues

### Issue 2: Friends Listening Now shows people from yesterday

1. Use a user who has friends, such as `nova`.
2. Create a listening event for one of that user's friends with `POST /songs/<song_id>/listen`.
3. Set the listen time to yesterday or any time within the last 24 hours but not today.
4. Request `GET /feed/<user_id>/listening-now` for the main user.
5. The friend still appears in the feed because the code uses a 24-hour cutoff instead of a calendar-day check.


### Issue 3: The same song keeps showing up twice in search

1. Choose a seeded multi-tag song, like After Hours. 
2. Send `GET /songs/search?q=After` or `GET /songs/search?q=Night`.
3. The response can include the same song more than once because the query outer-joins song_tags, which multiplies rows for songs that have several tags.


### Issue 5: The last song in a playlist never shows up

1. Pick a seeded playlist such as Late Night Vibes.
2. Send `GET /playlists/<playlist_id>/songs` for that playlist.
3. The response is missing the final song in the list because the service returns songs[:-1], which drops the last item.



## Root Cause Analysis 

## Issue 2
1. Issue number and title
Issue 2: Friends Listening Now shows people from yesterday.

2. How you reproduced it
- Seeded or created friend listening events where one friend listened yesterday and another listened today.
- Requested GET /feed/<user_id>/listening-now.
- Observed yesterday activity still appearing in the listening-now feed.

3. How you found the root cause (files looked at, navigation path)
- Started at routes/feed.py to confirm the endpoint path and service call.
- Followed that call to services/feed_service.py, specifically get_friends_listening_now.
- Verified model fields in models.py (ListeningEvent.listened_at).
- Confirmed intended behavior from README.md and seed_data.py comments (older events should not appear in listening-now).

4. The root cause
The service filtered by a rolling 24-hour window (now - 24 hours) instead of restricting to the current day. That allowed late-yesterday events to appear today.

5. Your fix and side-effect check
- Fix: Updated services/feed_service.py to filter listening-now by current UTC date using func.date(ListeningEvent.listened_at) == today_utc.
- Tests: Added tests/test_feed.py with two checks:
	- yesterday events are excluded from listening-now,
	- only the most recent event per friend is shown.
- Validation:
	- pytest tests/test_feed.py passed.
	- Full test run remained stable except for unrelated open issues at the time.


## Issue 3
1. Issue number and title
Issue 3: The same song keeps showing up twice in search.

2. How you reproduced it
- Used a multi-tag song in seed data (for example, songs with 3+ tags).
- Called GET /songs/search?q=<query matching the song title or artist>.
- Observed duplicate rows for the same song in some runs/environments because of join expansion.

3. How you found the root cause (files looked at, navigation path)
- Started at routes/songs.py search endpoint.
- Followed into services/search_service.py search_songs.
- Reviewed query shape and noticed an outer join to song_tags even though filtering only used Song.title and Song.artist.

4. The root cause
The query joined song_tags unnecessarily. For songs with multiple tags, that join can produce multiple rows for the same Song, causing duplicate search results.

5. Your fix and side-effect check
- Fix: Removed the outer join to song_tags and queried Song directly with title/artist filters.
- Side effects considered: tag data is still present in response because Song.to_dict() reads Song.tags via relationship loading; no change in API response shape.
- Validation:
	- pytest tests/test_search.py passed.
	- Full test run remained stable except for unrelated open issues at the time.


## Issue 5
1. Issue number and title
Issue 5: The last song in a playlist never shows up.

2. How you reproduced it
- Created or used a playlist with five songs.
- Called GET /playlists/<playlist_id>/songs.
- Observed only four songs returned, with the final song missing.

3. How you found the root cause (files looked at, navigation path)
- Started at routes/playlists.py GET /<playlist_id>/songs.
- Followed to services/playlist_service.py get_playlist_songs.
- Inspected final return expression and found list slicing logic.

4. The root cause
The function returned songs[:-1], which always drops the last element of the ordered song list.

5. Your fix and side-effect check
- Fix: Changed return value to include all songs (return [song.to_dict() for song in songs]).
- Validation:
	- pytest tests/test_playlists.py passed.
	- Full test run after fixes for issues 2, 3, and 5 showed only the known remaining streak bug (issue 1).


## git log --online screenshot 
![Git log screenshot](screenshot.png)