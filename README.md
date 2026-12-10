# RentHub

REST API for a housing rental platform in Germany (Django + DRF + MySQL).

**Stack:** Python 3.13, Django 5.2, Django REST Framework, SimpleJWT, MySQL 8.4 (SQLite for
development), Docker Compose, Caddy (HTTPS), AWS EC2, uv, pytest, ruff.

**Features**
- Listings: create, edit, delete, hide/show; address in Germany (city, district, federal state);
  up to 10 photos (checked, resized, metadata removed).
- Search and filters: keywords in title/description, price and rooms ranges, location, property
  type; ordering by price, date, views or reviews; pagination.
- Users: registration, JWT login/logout, roles Renter and Lessor (Django groups and permissions).
- Bookings: no overlapping dates (checked under a row lock), status flow with rules:
  renter cancels, lessor confirms/rejects/checks in.
- Reviews and ratings: only guests who actually stayed, once per booking.
- Analytics: listing views, search history, popular listings and searches.
- Swagger docs, unified JSON errors, login rate limiting, 603 tests (run on SQLite and MySQL),
  demo data command and an installable web client (PWA).

## Project layout

```
config/            # settings, root urls, wsgi/asgi
apps/
  urls.py          # main API router (/api/v1/...)
  common/          # shared errors, permissions, pagination (no models)
  users/           # registration, login (JWT), roles
  listings/        # listings CRUD, search, filters, sorting
  reservations/    # bookings and status transitions
  reviews/         # ratings and reviews
  analytics/       # search history, listing views, popularity
frontend/          # PWA demo client: page at /, files under /app/
```

Every app has the same core layers: `models/ serializers/ repositories/ services/
controllers/ tests/ urls.py`. Optional layers (`choices/ constants/ errors/ filters/
paginators/`) are added only to apps that need them.

## Demo client (PWA)

A small installable web app that uses the API, at the site root: **http://localhost:8000/** (the old `/app/` redirects there).
Search with filters, listing page with reviews and booking, my bookings (cancel, review),
incoming bookings for lessors (confirm, reject, check in, cancel), my listings (create with
photos, hide/show, add/delete photos, choose the cover).
The login page has one-click buttons for the demo accounts (run `seed` first).

- Plain HTML/CSS/JavaScript in `frontend/` — no build step, no Node.js.
- Served by Django from the same origin as the API (no CORS).
- PWA: manifest + service worker (offline app shell; API responses are never cached).

## API conventions

- Interactive docs: **Swagger UI at `/api/docs/`** (click *Authorize* and paste an access token).
- Base URL: `/api/v1/`. Auth: `Authorization: Bearer <access_token>`.
- Errors: `{"error": "<CODE>", "detail": ...}` with a matching HTTP status.
- Request bodies are JSON only; the one exception is the photo upload (`multipart/form-data`).
- Lists are paginated: `?page=<n>&page_size=<n>` →
  `{"count", "next", "previous", "results"}`. Listings: 12 per page, max 48
  (`ListingPagination`); other lists: 10 per page, max 50.

## Endpoints

### Auth (`/api/v1/auth/`)

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `register/` | public | Create account: `first_name`, `last_name`, `email`, `password` |
| POST | `login/` | public | `email` + `password` → `access`, `refresh`, `user` |
| POST | `refresh/` | public | `refresh` → new `access` + rotated `refresh` |
| POST | `logout/` | authenticated | Revoke the given `refresh` token |
| GET | `me/` | authenticated | Current user (with `roles` list) |

Roles are Django auth groups (`Renter`, `Lessor`). Every new user gets both (`DEFAULT_ROLES`):
anyone can rent and let out. An administrator can take a role away in the admin (Users → Groups);
rights then follow the groups (e.g. without `Lessor` no new listings).

### Listings (`/api/v1/listings/`)

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `` | public | Active listings (paginated) |
| POST | `` | Lessor group | Create a listing with nested `address` |
| GET | `my/` | authenticated | Own listings, including hidden ones |
| GET | `{id}/` | public | Listing details; hidden listings: owner only (others get 404) |
| PATCH | `{id}/` | owner | Partial update (including `address`) |
| DELETE | `{id}/` | owner | Delete listing and its address |
| PATCH | `{id}/availability/` | owner | `{"is_active": true\|false}` — show/hide |
| POST | `{id}/photos/` | owner | Upload a photo: `multipart/form-data`, file in `image` |
| PUT | `{id}/photos/order/` | owner | `{"photo_ids": [...]}` — new order, the first is the cover |
| DELETE | `{id}/photos/{photo_id}/` | owner | Delete a photo and its file |

**Photos.** JPEG, PNG or WebP, at most 5 MB (`PHOTO_TOO_LARGE`), at most 10 per listing
(409 `TOO_MANY_PHOTOS`). The content is checked with Pillow, not the file name
(`INVALID_PHOTO`). Every photo is stored as JPEG: turned upright, the longer side reduced to
1600 px, all metadata removed (phone photos carry the GPS position in EXIF), random file name.
The listing detail has `photos` (`id`, `url`, `position`); lists have `cover_url` (first photo,
taken in the same query). Files live in `MEDIA_ROOT` (`media/`, in Docker the `media_data`
volume) and are deleted together with the photo or the listing. In production Caddy serves
`/media/` itself; with `DEBUG=True` Django does.

Query parameters of `GET /listings/` (all optional, combinable):

| Parameter | Example | Meaning |
|---|---|---|
| `search` | `balcony berlin` | every word must appear in the title or description |
| `price_min`, `price_max` | `50`, `120.50` | price per night range (inclusive) |
| `rooms_min`, `rooms_max` | `2`, `3` | number of rooms range (inclusive) |
| `location` | `Berlin`, `Kreuzberg`, `Bayern`, `BY` | city, district, federal state name or code |
| `property_type` | `HOUSE,STUDIO` or repeated | one or more of `APARTMENT`, `STUDIO`, `HOUSE`, `ROOM` |
| `ordering` | `-views_count` | `price`, `-price`, `created_at`, `-created_at` (default), `views_count`, `-views_count`, `reviews_count`, `-reviews_count` |
| `page`, `page_size` | `2`, `20` | pagination (max page size 50) |

Invalid values or inverted ranges (`price_min > price_max`) return 400.

### Reservations (`/api/v1/reservations/`)

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `` | Renter group | Book: `listing_id`, `start_date` (check-in), `end_date` (check-out) |
| GET | `my/?state=active\|completed` | authenticated | Own bookings (active: upcoming/current; completed: finished, canceled, rejected, expired) |
| GET | `incoming/?status=...` | Lessor | Bookings of my listings, pending first |
| GET | `{id}/` | renter or listing owner | Booking details (others get 404) |
| PATCH | `{id}/status/` | renter or listing owner | `{"status": "..."}` — see transitions below |

Status transitions:

| Who | From | To | Rule |
|---|---|---|---|
| renter | `PENDING`, `CONFIRMED` | `CANCELED` | at least 2 days before check-in (`CANT_BE_CANCELED`) |
| lessor | `PENDING` | `CONFIRMED`, `REJECTED` | before the request expires (see below) |
| lessor | `CONFIRMED` | `CHECKED_IN` | during the stay: from check-in day, before check-out day (`CHECK_IN_TOO_EARLY`, `CHECK_IN_TOO_LATE`) |
| lessor | `CONFIRMED` | `CANCELED` | before the check-in day (`LESSOR_CANT_CANCEL`) |
| system | `PENDING` | `EXPIRED` | no answer within 48 hours, or the check-in day is over |

A status the role can't set → 403 `STATUS_NOT_ALLOWED_FOR_ROLE`; a transition not allowed
from the current status → 409 `INVALID_STATUS_TRANSITION`. `REJECTED`, `CANCELED`,
`CHECKED_IN`, `EXPIRED` are final. Canceled, rejected and expired bookings free their dates.
`canceled_by` (`RENTER`/`LESSOR`) records who canceled.

**Unanswered requests expire.** A `PENDING` request the lessor did not answer within 48 hours
(at the latest by the end of its check-in day) no longer holds its dates and can't be confirmed:
any status change returns 409 `RESERVATION_EXPIRED` and saves `EXPIRED`.
`uv run python manage.py expire_reservations` marks all of them `EXPIRED`; on the server it runs
hourly (systemd timer `renthub-expire`).

- `end_date` is the check-out day: 10 → 13 is 3 nights; back-to-back bookings don't overlap.
- `price_per_night` and `total_price` (= nights × price per night) are fixed at booking time.
- A stay is at most 90 nights (`STAY_TOO_LONG`), check-in at most 365 days ahead (`BOOKING_TOO_FAR_AHEAD`).
- Errors: `DATE_IN_PAST`, `START_DATE_GREATER_END_DATE` (400), `CANNOT_BOOK_OWN_LISTING` (403),
  `LISTING_NOT_FOUND` (404), `DATE_IS_OCCUPIED` (409).
- A listing that has reservations cannot be deleted (409 `LISTING_HAS_RESERVATIONS`) — hide it.
- Once a listing has bookings (not canceled, rejected or expired) or reviews, its address,
  property type and rooms can't change (409 `LISTING_FIELDS_LOCKED`), so reviews keep describing
  the same place. Title, description, price and visibility stay editable.

### Reviews (`/api/v1/reviews/`)

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `?listing_id=<id>` | public | Reviews of a listing, newest first (paginated) |
| POST | `` | Renter group | `reservation_id`, `rating` (1–5), `comment` |

Only the guest of a confirmed reservation (`CONFIRMED` or `CHECKED_IN`) can review, from the
check-out day, once per reservation (`STAY_NOT_ACCEPTED`, `STAY_NOT_FINISHED`,
`REVIEW_ALREADY_EXISTS` → 400). The check-in mark does not matter: otherwise the lessor would
decide who may review.
Listings include `avg_rating` (1 decimal, `null` without reviews) and `reviews_count`.

### Analytics (`/api/v1/analytics/`)

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `popular-listings/` | public | Active listings, most viewed first (paginated) |
| GET | `popular-searches/` | public | Search phrases with counts, most frequent first |
| GET | `my-searches/` | authenticated | Own search history, newest first |

Every `GET /listings/{id}/` is recorded as a view (anonymous visitors too; the owner's own
views are not counted). Listings include `views_count`.

A keyword search (`GET /listings/?search=...`) is saved to the search history on its first
page only, normalized to lowercase with single spaces.

Request bodies must be JSON (`Content-Type: application/json`); other formats get 415.

## Local run

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync                       # creates .venv and installs deps from uv.lock
cp .env.example .env          # development uses SQLite (db.sqlite3) by default
uv run python manage.py migrate
uv run python manage.py seed            # demo data (optional)
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

## Demo data

`uv run python manage.py seed` creates demo users, 42 listings (41 active) in 14 German cities,
bookings in every status, reviews, views, searches and drawn demo photos (3 for each hand-made
listing, a cover for the rest, uploaded through the same service as real ones) — enough for several pages of results
(12 listings per page). The data is deterministic: every run creates the same set.
`--reset` recreates it. Dates are relative to the day of seeding, and pending requests expire
48 hours later: run `seed --reset` before a demo.
Only users `@demo.example.com` and their data are touched. Password for all: `Demo-Pass-2026`.

| Email | Role | Try |
|---|---|---|
| `anna@demo.example.com` | Lessor | confirm or reject the pending booking of the Kreuzberg loft |
| `max@demo.example.com` | Lessor | pending booking of the Munich house |
| `julia@demo.example.com` | Renter + Lessor | check in today's guest in Leipzig |
| `lena@demo.example.com` | Renter | book, see active and completed bookings |
| `tom@demo.example.com` | Renter | review the finished stay in Köln, cancel the Hamburg booking |
| `sophie@demo.example.com` | Renter | — |
| `lukas@demo.example.com` | Lessor | owns most generated listings, has pending bookings |

## Development

```bash
uv run pytest                 # tests
uv run ruff check .           # lint
uv run ruff format .          # format
```

## Docker

```bash
cp .env.example .env          # set a real SECRET_KEY
docker compose up --build -d  # MySQL 8.4 + gunicorn (3 workers), migrations run on start
                              # photos are kept in the media_data volume
docker compose exec web python manage.py seed            # demo data (optional)
docker compose exec web python manage.py createsuperuser
```

Run the test suite against MySQL (tests need to create the `renthub_test` database, so they
connect as MySQL root):

```bash
docker compose run --rm web sh -c 'uv sync --frozen --no-install-project && DB_USER=root DB_PASSWORD="$DB_ROOT_PASSWORD" pytest'
```

Stop: `docker compose down` (add `-v` to also delete the MySQL data).

API: http://localhost:8000/api/v1/, admin: http://localhost:8000/admin/,
Swagger UI: http://localhost:8000/api/docs/ (OpenAPI schema: `/api/schema/`)

## Deploy to AWS EC2

Live: `https://<server-ip-with-dashes>.sslip.io` (app at `/`, Swagger `/api/docs/`, admin `/admin/`).

Production = the same Docker images plus `docker-compose.prod.yml`: **Caddy** in front
terminates HTTPS (free Let's Encrypt certificate for a `*.sslip.io` name that points to the
server's IP), Django runs with `DEBUG=False` behind it and is not reachable from outside.

### One command (AWS CLI configured, an EC2 key pair exists)

```bash
KEY_NAME=<your-key-pair> deploy/aws-create.sh
```

It creates a security group (SSH from your current IP only, 80/443 for everyone) and an
Ubuntu 24.04 `t3.micro` instance whose first boot runs
[`deploy/server-setup.sh`](deploy/server-setup.sh). After about 3 minutes the site is up with
HTTPS, demo data and an admin user. The script prints the address and the commands below:

```bash
ssh -i ~/.ssh/<key>.pem ubuntu@<IP> 'sudo tail -f /var/log/renthub-setup.log'        # progress
ssh -i ~/.ssh/<key>.pem ubuntu@<IP> 'sudo cat /root/renthub-admin-credentials.txt'     # admin login
```

### Without the CLI (AWS console)

EC2 → **Launch instance**: Ubuntu 24.04, `t3.micro`, 20 GB, your key pair, a security group
with ports 22 (your IP), 80 and 443 (anywhere). Under **Advanced details → User data** paste
the content of `deploy/server-setup.sh`. Launch, wait about 3 minutes, open
`https://<ip-with-dashes>.sslip.io/`.

On any existing Ubuntu server the same script can be run by hand:
`git clone https://github.com/VadymSlyvkanych/renthub.git && sudo bash renthub/deploy/server-setup.sh`.

### What `server-setup.sh` does

2 GB swap → Docker from Docker's repository → clones the project to `/opt/renthub` →
creates `.env` with random secrets (mode 600, never overwritten) → installs the boot service
`renthub` and the hourly timer `renthub-expire` → starts the containers → demo data → admin
user with a random password. Running it again is safe: finished steps are skipped (this is also
how an existing server gets new systemd units after `git pull`).

### Stop / start and the changing IP

An EC2 instance gets a new public IP after stop/start. The `renthub` service runs
[`deploy/update-address.sh`](deploy/update-address.sh) on every boot: it reads the new IP from
the instance metadata, writes `SITE_ADDRESS`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` to `.env`
and restarts the containers; Caddy gets a certificate for the new name by itself. So after
**Start** just open `https://<new-ip-with-dashes>.sslip.io/` — no manual steps.

From your computer:

```bash
deploy/aws-start.sh <name>   # start, wait until the site answers, print its URL
deploy/aws-stop.sh <name>    # stop (only the disk is billed while stopped)
```

**Update** after a push: `cd /opt/renthub && sudo git pull && sudo systemctl restart renthub`.

Notes:
- `BEHIND_HTTPS_PROXY=True` and `NUM_PROXIES=1` are set by `docker-compose.prod.yml`: Django
  trusts the proxy's `X-Forwarded-Proto`, and login rate limiting uses the real client IP;
- rate-limit counters live in a MySQL cache table (`CACHE_BACKEND=db`), shared by all gunicorn workers;
- SSH is allowed only from the IP you had when the security group was created.
