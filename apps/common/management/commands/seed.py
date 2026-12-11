"""Demo data for development and the project defense.

    uv run python manage.py seed           # create (skipped if demo data exists)
    uv run python manage.py seed --reset   # delete demo data and create it again

Only touches users with emails @demo.example.com and their data.
"""

import random
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.analytics.models import ListingView, SearchQuery
from apps.common.management.commands._demo_photos import demo_photos
from apps.listings.models import Address, Listing, ListingPhoto
from apps.listings.services import ListingPhotoService
from apps.reservations.choices import ReservationStatus as S
from apps.reservations.models import Reservation
from apps.reservations.services import ReservationService
from apps.reviews.models import Review
from apps.users.choices import RoleChoices as R
from apps.users.models import User
from apps.users.repositories import UserRepository

DEMO_DOMAIN = "demo.example.com"
DEMO_PASSWORD = "Demo-Pass-2026"
# Demo photos (Pexels): several for the hand-made listings, a cover for the rest.
SCENARIO_PHOTOS = 4
GENERATED_PHOTOS = 1

USERS = [
    # key, first name, last name, roles
    ("anna", "Anna", "Schmidt", [R.LESSOR]),
    ("max", "Max", "Müller", [R.LESSOR]),
    ("lena", "Lena", "Weber", [R.RENTER]),
    ("tom", "Tom", "Becker", [R.RENTER]),
    ("sophie", "Sophie", "Wagner", [R.RENTER]),
    ("julia", "Julia", "Hoffmann", [R.RENTER, R.LESSOR]),
    ("lukas", "Lukas", "Fischer", [R.LESSOR]),  # owns most generated listings
]

LISTINGS = [
    # key, owner, title, description, price, rooms, type, address, is_active
    (
        "berlin_loft",
        "anna",
        "Sunny loft in Kreuzberg",
        "Big balcony, quiet street, close to the canal.",
        "95.00",
        2,
        "APARTMENT",
        ("BE", "Berlin", "Kreuzberg", "Oranienstraße 12", "10999"),
        True,
    ),
    (
        "berlin_studio",
        "anna",
        "Compact studio near Alexanderplatz",
        "Perfect for a city trip, U-Bahn 3 min.",
        "60.00",
        1,
        "STUDIO",
        ("BE", "Berlin", "Mitte", "Karl-Liebknecht-Str. 5", "10178"),
        True,
    ),
    (
        "munich_house",
        "max",
        "Family house with garden",
        "Garden, garage, playground nearby.",
        "210.00",
        5,
        "HOUSE",
        ("BY", "München", "Schwabing", "Leopoldstraße 80", "80802"),
        True,
    ),
    (
        "munich_room",
        "max",
        "Room in a shared flat",
        "Students welcome, bright room with a desk.",
        "35.00",
        1,
        "ROOM",
        ("BY", "München", "Maxvorstadt", "Türkenstraße 30", "80799"),
        True,
    ),
    (
        "hamburg_flat",
        "anna",
        "Harbour view apartment",
        "Balcony with a view of the Elbe.",
        "130.00",
        3,
        "APARTMENT",
        ("HH", "Hamburg", "Altona", "Elbchaussee 3", "22765"),
        True,
    ),
    (
        "cologne_flat",
        "max",
        "Altbau apartment near the Dom",
        "High ceilings, 5 minutes to the cathedral.",
        "85.00",
        2,
        "APARTMENT",
        ("NW", "Köln", "Altstadt-Nord", "Domkloster 2", "50667"),
        True,
    ),
    (
        "leipzig_studio",
        "julia",
        "Creative studio in Plagwitz",
        "Loft style, near the river.",
        "50.00",
        1,
        "STUDIO",
        ("SN", "Leipzig", "Plagwitz", "Karl-Heine-Str. 40", "04229"),
        True,
    ),
    (
        "dresden_house",
        "julia",
        "Townhouse on the Elbe",
        "Quiet area with a terrace.",
        "150.00",
        4,
        "HOUSE",
        ("SN", "Dresden", "Neustadt", "Königsbrücker Str. 15", "01099"),
        True,
    ),
    (
        "nuremberg_flat",
        "max",
        "Modern apartment in the old town",
        "Balcony, view of the castle.",
        "75.00",
        2,
        "APARTMENT",
        ("BY", "Nürnberg", "Altstadt", "Burgstraße 7", "90403"),
        True,
    ),
    (
        "frankfurt_flat",
        "anna",
        "Business apartment (renovation)",
        "Hidden while renovated.",
        "110.00",
        2,
        "APARTMENT",
        ("HE", "Frankfurt am Main", "Westend", "Bockenheimer Landstr. 1", "60325"),
        False,
    ),
]

RESERVATIONS = [
    # listing, guest, check-in offset (days from today), nights, status, review (rating, comment)
    ("berlin_loft", "lena", -30, 4, S.CHECKED_IN, (5, "Wonderful loft, great host!")),
    ("berlin_loft", "tom", -20, 3, S.CHECKED_IN, (4, "Nice place, a bit noisy at night.")),
    ("munich_house", "sophie", -15, 7, S.CHECKED_IN, (5, "Perfect for our family.")),
    ("hamburg_flat", "lena", -10, 2, S.CHECKED_IN, (3, "Great view, small kitchen.")),
    ("cologne_flat", "tom", -5, 3, S.CHECKED_IN, None),  # can be reviewed in the demo
    ("berlin_loft", "sophie", 7, 3, S.PENDING, None),  # anna can confirm/reject
    ("munich_house", "lena", 14, 5, S.PENDING, None),  # max can confirm/reject
    ("hamburg_flat", "tom", 10, 4, S.CONFIRMED, None),  # tom can still cancel
    ("leipzig_studio", "lena", 0, 3, S.CONFIRMED, None),  # julia can check in today
    ("berlin_studio", "tom", 20, 2, S.CANCELED, None),
    ("munich_room", "sophie", 25, 6, S.REJECTED, None),
    ("cologne_flat", "lena", 30, 2, S.EXPIRED, None),  # the lessor did not answer
]

VIEWS = {
    "berlin_loft": 25,
    "munich_house": 18,
    "hamburg_flat": 12,
    "cologne_flat": 7,
    "berlin_studio": 3,
}

SEARCHES = [
    ("lena", "balcony", 4),
    ("tom", "balcony", 2),
    ("sophie", "garden", 3),
    ("tom", "altbau", 2),
    ("lena", "harbour view", 1),
    ("sophie", "students", 1),
]


# ---------- generated catalog (for pagination and search) ----------
# Deterministic (fixed seed): every run produces the same data.

GENERATED_LISTINGS = 32
GENERATOR_SEED = 2026

CITIES = [
    # state, city, base postal code, price factor, districts
    ("BE", "Berlin", 10115, 1.10, ["Friedrichshain", "Neukölln", "Charlottenburg", "Pankow"]),
    ("HH", "Hamburg", 20095, 1.15, ["Eimsbüttel", "St. Pauli", "Winterhude"]),
    ("BY", "München", 80331, 1.30, ["Haidhausen", "Sendling", "Bogenhausen"]),
    ("NW", "Köln", 50667, 1.00, ["Ehrenfeld", "Deutz", "Sülz"]),
    ("HE", "Frankfurt am Main", 60311, 1.20, ["Sachsenhausen", "Bornheim", "Nordend"]),
    ("BW", "Stuttgart", 70173, 1.10, ["Stuttgart-West", "Bad Cannstatt", "Degerloch"]),
    ("NW", "Düsseldorf", 40213, 1.05, ["Bilk", "Pempelfort", "Oberkassel"]),
    ("SN", "Leipzig", 4109, 0.85, ["Connewitz", "Gohlis", "Südvorstadt"]),
    ("NI", "Hannover", 30159, 0.90, ["List", "Linden", "Südstadt"]),
    ("HB", "Bremen", 28195, 0.90, ["Viertel", "Neustadt", "Schwachhausen"]),
    ("BB", "Potsdam", 14467, 0.95, ["Babelsberg", "Bornstedt"]),
    ("MV", "Rostock", 18055, 0.85, ["Warnemünde", "Kröpeliner-Tor-Vorstadt"]),
]
STREETS = [
    "Hauptstraße",
    "Bahnhofstraße",
    "Lindenallee",
    "Schillerstraße",
    "Goethestraße",
    "Parkstraße",
    "Mühlenweg",
    "Rosenstraße",
    "Bergstraße",
    "Gartenweg",
]
LISTING_TEMPLATES = {
    # type: (title templates, rooms range, base price range)
    "APARTMENT": (
        ["Bright apartment in {d}", "Modern flat in {d}", "Cosy apartment near {d} park"],
        (2, 4),
        (60, 120),
    ),
    "STUDIO": (["Compact studio in {d}", "Studio with a view in {d}"], (1, 1), (40, 70)),
    "HOUSE": (["Family house in {d}", "Townhouse in {d}"], (4, 6), (130, 220)),
    "ROOM": (["Room in a shared flat, {d}", "Quiet room in {d}"], (1, 1), (25, 45)),
}
FEATURES = [
    "balcony",
    "garden",
    "fireplace",
    "rooftop terrace",
    "fast Wi-Fi",
    "washing machine",
    "bike storage",
    "quiet street",
    "close to the U-Bahn",
    "near the park",
]
GENERATED_OWNERS = ["lukas", "lukas", "max", "julia"]  # not anna: her demo scenario stays as is
GUESTS = ["lena", "tom", "sophie"]
REVIEW_TEXTS = {
    5: ["Perfect stay, highly recommended!", "Everything was great.", "Wonderful host."],
    4: ["Very nice, small details to improve.", "Good location, comfortable."],
    3: ["Okay for the price.", "Fine, but a bit noisy."],
    2: ["Not as described.", "Cleanliness could be better."],
}
RATING_WEIGHTS = [5, 5, 5, 4, 4, 4, 3, 2]
EXTRA_SEARCHES = [
    ("lena", "garden", 2),
    ("tom", "close to the u-bahn", 2),
    ("sophie", "quiet street", 3),
    ("lena", "fireplace", 1),
    ("tom", "family house", 2),
    ("sophie", "rooftop terrace", 2),
    ("lena", "studio", 2),
    ("tom", "berlin", 3),
    ("sophie", "münchen", 2),
]


def demo_email(key: str) -> str:
    return f"{key}@{DEMO_DOMAIN}"


class Command(BaseCommand):
    help = "Create demo users, listings, bookings, reviews, views and searches."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--reset", action="store_true", help="Delete demo data first.")

    @transaction.atomic
    def handle(self, *args, reset: bool = False, **options) -> None:
        demo_users = User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}")
        if demo_users.exists():
            if not reset:
                self.stdout.write(self.style.WARNING("Demo data already exists. Use --reset."))
                return
            self._delete_demo_data(demo_users)

        users = self._create_users()
        listings = self._create_listings(users)
        self._create_reservations(users, listings)
        self._create_views(users, listings)
        self._create_searches(users)
        self._create_generated_catalog(users)
        self._create_photos(listings)
        self._print_summary()

    # ---------- delete ----------

    @staticmethod
    def _delete_demo_data(demo_users) -> None:
        # Order matters: reviews -> reservations -> listings (PROTECT relations).
        demo_listings = Listing.objects.filter(owner__in=demo_users)
        Review.objects.filter(listing__in=demo_listings).delete()
        Reservation.objects.filter(listing__in=demo_listings).delete()
        Review.objects.filter(user__in=demo_users).delete()
        Reservation.objects.filter(user__in=demo_users).delete()
        demo_listings.delete()  # addresses and views cascade
        SearchQuery.objects.filter(user__in=demo_users).delete()
        # Searches made without logging in belong to nobody: clear them too, so the
        # "popular searches" of a demo start from the seeded phrases only.
        SearchQuery.objects.filter(user__isnull=True).delete()
        ListingView.objects.filter(user__in=demo_users).delete()
        demo_users.delete()

    # ---------- create ----------

    @staticmethod
    def _create_users() -> dict[str, User]:
        repository = UserRepository()
        users = {}
        for key, first_name, last_name, roles in USERS:
            user = repository.create(
                email=demo_email(key),
                password=DEMO_PASSWORD,
                first_name=first_name,
                last_name=last_name,
                # Log in as "anna" too; generated (anna2...) if a real user took it.
                username=None if repository.exists_by_username(key) else key,
            )
            for role in roles:
                repository.add_role(user, role)
            users[key] = user
        return users

    @staticmethod
    def _create_listings(users: dict[str, User]) -> dict[str, Listing]:
        listings = {}
        now = timezone.now()
        for age, row in enumerate(reversed(LISTINGS)):
            key, owner, title, description, price, rooms, kind, address, active = row
            listing = Listing.objects.create(
                owner=users[owner],
                title=title,
                description=description,
                price=Decimal(price),
                rooms=rooms,
                property_type=kind,
                is_active=active,
            )
            # Spread creation dates so "newest first" ordering is visible.
            Listing.objects.filter(pk=listing.pk).update(created_at=now - timedelta(days=age))
            state, city, district, street, postal_code = address
            Address.objects.create(
                listing=listing,
                federal_state=state,
                city=city,
                district=district,
                street=street,
                postal_code=postal_code,
            )
            listings[key] = listing
        return listings

    @staticmethod
    def _create_reservations(users: dict[str, User], listings: dict[str, Listing]) -> None:
        # Inserted directly: past stays can't be booked through the API.
        today = timezone.localdate()
        for listing_key, guest, offset, nights, status, review in RESERVATIONS:
            listing = listings[listing_key]
            start = today + timedelta(days=offset)
            end = start + timedelta(days=nights)
            reservation = Reservation.objects.create(
                listing=listing,
                user=users[guest],
                start_date=start,
                end_date=end,
                status=status,
                canceled_by=R.RENTER if status == S.CANCELED else "",
                price_per_night=listing.price,
                total_price=ReservationService.calculate_total_price(listing, start, end),
            )
            if review:
                rating, comment = review
                Review.objects.create(
                    reservation=reservation,
                    listing=listing,
                    user=users[guest],
                    rating=rating,
                    comment=comment,
                )

    @staticmethod
    def _create_views(users: dict[str, User], listings: dict[str, Listing]) -> None:
        viewers = [users["lena"], users["tom"], users["sophie"]]
        ListingView.objects.bulk_create(
            ListingView(listing=listings[key], user=viewers[i % len(viewers)])
            for key, count in VIEWS.items()
            for i in range(count)
        )

    @staticmethod
    def _create_searches(users: dict[str, User]) -> None:
        SearchQuery.objects.bulk_create(
            SearchQuery(user=users[user], query=query)
            for user, query, times in SEARCHES
            for _ in range(times)
        )

    # ---------- generated catalog ----------

    def _create_generated_catalog(self, users: dict[str, User]) -> None:
        """32 more active listings with bookings, reviews and views.

        Older than the scenario listings, so the defense scenarios stay on the
        first page; fewer views than "Sunny loft", so it stays the most popular.
        """
        rng = random.Random(GENERATOR_SEED)
        today = timezone.localdate()
        now = timezone.now()
        types = list(LISTING_TEMPLATES)
        views = []

        for i in range(GENERATED_LISTINGS):
            state, city, base_zip, factor, districts = CITIES[i % len(CITIES)]
            district = districts[(i // len(CITIES)) % len(districts)]
            kind = types[i % len(types)]
            titles, (rooms_min, rooms_max), (price_min, price_max) = LISTING_TEMPLATES[kind]
            features = rng.sample(FEATURES, 2)
            listing = Listing.objects.create(
                owner=users[GENERATED_OWNERS[i % len(GENERATED_OWNERS)]],
                title=rng.choice(titles).format(d=district),
                description=f"{features[0].capitalize()}, {features[1]}. {city}, {district}.",
                price=Decimal(round(rng.uniform(price_min, price_max) * factor)),
                rooms=rng.randint(rooms_min, rooms_max),
                property_type=kind,
            )
            Listing.objects.filter(pk=listing.pk).update(
                created_at=now - timedelta(days=len(LISTINGS) + 1 + i, hours=rng.randint(0, 23))
            )
            Address.objects.create(
                listing=listing,
                federal_state=state,
                city=city,
                district=district,
                street=f"{rng.choice(STREETS)} {rng.randint(1, 120)}",
                postal_code=f"{base_zip + rng.randint(0, 80):05d}",
            )

            # Bookings per listing never overlap: past stays far apart, future ones later.
            if i % 3 == 0:
                self._generated_stay(listing, users, rng, today, start=-60 - i, review=True)
            if i % 4 == 1:
                self._generated_stay(listing, users, rng, today, start=-120 - i, review=True)
            if i % 5 == 2:
                self._generated_stay(listing, users, rng, today, start=20 + i, status=S.CONFIRMED)
            if i % 7 == 3:
                self._generated_stay(listing, users, rng, today, start=45 + i, status=S.PENDING)

            guests = [users[key] for key in GUESTS]
            views_count = rng.randint(0, 15)  # fewer than "Sunny loft" (25): it stays the top
            views += [
                ListingView(listing=listing, user=rng.choice(guests)) for _ in range(views_count)
            ]

        ListingView.objects.bulk_create(views)
        SearchQuery.objects.bulk_create(
            SearchQuery(user=users[user], query=query)
            for user, query, times in EXTRA_SEARCHES
            for _ in range(times)
        )

    @staticmethod
    def _generated_stay(listing, users, rng, today, *, start, status=S.CHECKED_IN, review=False):
        guest = users[rng.choice(GUESTS)]
        start_date = today + timedelta(days=start)
        end_date = start_date + timedelta(days=rng.randint(2, 5))
        reservation = Reservation.objects.create(
            listing=listing,
            user=guest,
            start_date=start_date,
            end_date=end_date,
            status=status,
            price_per_night=listing.price,
            total_price=ReservationService.calculate_total_price(listing, start_date, end_date),
        )
        if review:
            rating = rng.choice(RATING_WEIGHTS)
            Review.objects.create(
                reservation=reservation,
                listing=listing,
                user=guest,
                rating=rating,
                comment=rng.choice(REVIEW_TEXTS[rating]),
            )

    @staticmethod
    def _create_photos(scenario_listings: dict[str, Listing]) -> None:
        """Through ListingPhotoService, like a real upload (checks, resize, storage)."""
        service = ListingPhotoService()
        scenario_ids = {listing.pk for listing in scenario_listings.values()}
        demo_listings = Listing.objects.filter(owner__email__endswith=DEMO_DOMAIN).order_by("id")
        numbers = Counter()  # listings of each type so far
        for listing in demo_listings:
            count = SCENARIO_PHOTOS if listing.pk in scenario_ids else GENERATED_PHOTOS
            for upload in demo_photos(listing.property_type, count, numbers[listing.property_type]):
                service.add(listing, upload)
            numbers[listing.property_type] += 1

    def _print_summary(self) -> None:
        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"Password for all demo users: {DEMO_PASSWORD}")
        for key, first_name, _, roles in USERS:
            self.stdout.write(f"  {demo_email(key):<28} {first_name:<8} {', '.join(roles)}")
        listings = Listing.objects.filter(owner__email__endswith=DEMO_DOMAIN)
        counts = {
            "listings": listings.count(),
            "active": listings.filter(is_active=True).count(),
            "reservations": Reservation.objects.filter(listing__in=listings).count(),
            "reviews": Review.objects.filter(listing__in=listings).count(),
            "views": ListingView.objects.filter(listing__in=listings).count(),
            "photos": ListingPhoto.objects.filter(listing__in=listings).count(),
        }
        self.stdout.write(
            "{listings} listings ({active} active), {reservations} reservations, "
            "{reviews} reviews, {views} views, {photos} photos.".format(**counts)
        )
