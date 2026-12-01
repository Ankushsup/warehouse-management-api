from django.contrib.auth.models import AbstractUser
from django.db import models

TRANSFER_POINT = "A1"
LOCATION_CODES = tuple(f"{column}{row}" for row in range(1, 6) for column in "ABCDE")
STORAGE_CODES = tuple(code for code in LOCATION_CODES if code != TRANSFER_POINT)
CAPACITY = len(STORAGE_CODES)
SHUTTLE_ID = "SH-01"


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        AUDITOR = "auditor", "Auditor"
        TECHNICIAN = "technician", "Technician"

    is_demo = models.BooleanField(default=False)
    role = models.CharField(max_length=10, choices=Role, default=Role.TECHNICIAN)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=["admin", "auditor", "technician"]), name="user_role_valid"),
        ]


class Location(models.Model):
    code = models.CharField(max_length=2, primary_key=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(code__in=STORAGE_CODES), name="storage_code_valid"),
        ]


class Pallet(models.Model):
    number = models.CharField(max_length=64, unique=True)
    barcode = models.CharField(max_length=64, unique=True)
    product_name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField()
    location = models.OneToOneField(Location, on_delete=models.PROTECT, related_name="pallet")
    loaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name="pallet_quantity_positive"),
        ]


class Shuttle(models.Model):
    identifier = models.CharField(max_length=32, primary_key=True)
    status = models.CharField(max_length=32)
    battery_percentage = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(battery_percentage__lte=100), name="shuttle_battery_valid"),
        ]


class OccupancyDay(models.Model):
    date = models.DateField(primary_key=True)
    occupied = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(occupied__lte=CAPACITY), name="occupancy_within_capacity"),
        ]
