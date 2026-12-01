import os
from datetime import timedelta

from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from warehouse.models import SHUTTLE_ID, OccupancyDay, Pallet, Shuttle, User

SAMPLE_PALLETS = (
    ("B1", "Bearing assemblies", 48),
    ("D1", "Hydraulic seals", 72),
    ("A2", "Drive belts", 36),
    ("C2", "Coupling kits", 24),
    ("E2", "Filter cartridges", 60),
    ("B3", "Mounting brackets", 96),
    ("D3", "Control housings", 18),
    ("C4", "Cable glands", 120),
    ("A5", "Sensor modules", 32),
    ("D5", "Terminal blocks", 64),
)


class Command(BaseCommand):
    help = "Prepare demo users and initial stock. Existing non-demo accounts and stock are preserved."

    def add_arguments(self, parser):
        parser.add_argument("--hosted", action="store_true", help="Use the three prescribed hosted usernames.")

    def handle(self, *args, **options):
        accounts = []
        for role in User.Role:
            prefix = f"EVAL_{role.upper()}"
            username = f"demo_{role}" if options["hosted"] else os.getenv(f"{prefix}_USERNAME", "")
            username = User.normalize_username(username)
            password = os.getenv(f"{prefix}_PASSWORD", "")
            if not username or not password:
                raise CommandError(f"Provide the username and password environment values for {prefix}.")
            try:
                UnicodeUsernameValidator()(username)
            except ValidationError as error:
                raise CommandError(f"Invalid username for {prefix}.") from error
            if len(username) > 150:
                raise CommandError(f"Username exceeds 150 characters for {prefix}.")
            if options["hosted"] and (not 12 <= len(password) <= 128 or any(char.isspace() for char in password)):
                raise CommandError("Hosted demo passwords must contain 12–128 characters and no whitespace.")
            accounts.append((username, password, role))
        if len({username for username, _, _ in accounts}) != len(accounts):
            raise CommandError("Each demo role needs a distinct username.")
        if options["hosted"] and len({password for _, password, _ in accounts}) != len(accounts):
            raise CommandError("Each hosted demo role needs a distinct password.")

        with transaction.atomic():
            Shuttle.objects.select_for_update().get(pk=SHUTTLE_ID)
            for username, password, role in accounts:
                user, _ = User.objects.get_or_create(username=username, defaults={"is_demo": True})
                if not user.is_demo:
                    raise CommandError(f"An existing non-demo account uses the configured {role} username.")
                user.role = role
                user.is_active = True
                if not user.check_password(password):
                    user.set_password(password)
                user.save(update_fields=["role", "is_active", "password"])

            if not OccupancyDay.objects.exists():
                if not Pallet.objects.exists():
                    Pallet.objects.bulk_create([
                        Pallet(number=f"PLT-{1001 + index}", barcode=f"WH-{10001 + index}",
                               product_name=product, quantity=quantity, location_id=location)
                        for index, (location, product, quantity) in enumerate(SAMPLE_PALLETS)
                    ])
                today = timezone.localdate()
                OccupancyDay.objects.bulk_create([
                    OccupancyDay(date=today - timedelta(days=6 - index), occupied=count)
                    for index, count in enumerate([5, 7, 6, 9, 8, 11, Pallet.objects.count()])
                ])

        self.stdout.write(self.style.SUCCESS("Demo setup complete."))
