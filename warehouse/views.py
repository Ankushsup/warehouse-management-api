from datetime import timedelta

from django.db import IntegrityError, OperationalError, connection, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CAPACITY, LOCATION_CODES, SHUTTLE_ID, STORAGE_CODES, TRANSFER_POINT, OccupancyDay, Pallet, Shuttle, User
from .serializers import AccountSerializer, LoadSerializer, PalletSerializer, ShuttleSerializer, UnloadSerializer, UserSerializer


class StockAccess(BasePermission):
    def has_permission(self, request, view):
        return request.user.role in (User.Role.TECHNICIAN, User.Role.ADMIN)


class DashboardAccess(BasePermission):
    def has_permission(self, request, view):
        return request.user.role in (User.Role.AUDITOR, User.Role.ADMIN)


class UserAccess(BasePermission):
    def has_permission(self, request, view):
        return request.user.role == User.Role.ADMIN


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT


class WarehouseBusy(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The warehouse is busy. Refresh the map before retrying."


def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except OperationalError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class MapView(APIView):
    def get(self, request):
        pallets = {pallet["location"]: pallet for pallet in PalletSerializer(Pallet.objects.all(), many=True).data}
        locations = []
        for code in LOCATION_CODES:
            pallet = pallets.get(code)
            state = "transfer" if code == TRANSFER_POINT else "occupied" if pallet else "free"
            locations.append({"code": code, "state": state, "pallet": pallet})
        return Response({"locations": locations, "capacity": CAPACITY})


class ShuttleView(APIView):
    def get(self, request):
        return Response(ShuttleSerializer(get_object_or_404(Shuttle, pk=SHUTTLE_ID)).data)


def record_occupancy():
    OccupancyDay.objects.update_or_create(
        date=timezone.localdate(), defaults={"occupied": Pallet.objects.count()}
    )


class LoadView(APIView):
    permission_classes = [IsAuthenticated, StockAccess]

    def post(self, request):
        form = LoadSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        try:
            with transaction.atomic():
                Shuttle.objects.select_for_update().get(pk=SHUTTLE_ID)
                if Pallet.objects.filter(location_id=data["location"]).exists():
                    raise Conflict("This storage location is already occupied.")
                if Pallet.objects.filter(number=data["number"]).exists():
                    raise Conflict("This pallet number is already in stock.")
                if Pallet.objects.filter(barcode=data["barcode"]).exists():
                    raise Conflict("This barcode is already in stock.")
                pallet = Pallet.objects.create(
                    number=data["number"], barcode=data["barcode"], product_name=data["product_name"],
                    quantity=data["quantity"], location_id=data["location"],
                )
                record_occupancy()
        except IntegrityError as error:
            raise Conflict("Stock changed or the location is unavailable. Refresh the map and try again.") from error
        except OperationalError as error:
            raise WarehouseBusy() from error
        return Response(PalletSerializer(pallet).data, status=status.HTTP_201_CREATED)


class UnloadView(APIView):
    permission_classes = [IsAuthenticated, StockAccess]

    def post(self, request, code):
        if code not in STORAGE_CODES:
            raise Conflict("Choose a valid storage location.")
        form = UnloadSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                Shuttle.objects.select_for_update().get(pk=SHUTTLE_ID)
                pallet = Pallet.objects.filter(location_id=code).first()
                if pallet is None or pallet.id != form.validated_data["pallet_id"]:
                    raise Conflict("The selected pallet is no longer at this location.")
                pallet.delete()
                record_occupancy()
        except OperationalError as error:
            raise WarehouseBusy() from error
        return Response(status=status.HTTP_204_NO_CONTENT)


class DashboardView(APIView):
    permission_classes = [IsAuthenticated, DashboardAccess]

    def get(self, request):
        pallets = PalletSerializer(Pallet.objects.order_by("location_id"), many=True).data
        today = timezone.localdate()
        start = today - timedelta(days=6)
        prior = OccupancyDay.objects.filter(date__lt=start).order_by("-date").first()
        snapshots = dict(OccupancyDay.objects.filter(date__range=(start, today)).values_list("date", "occupied"))
        occupied = prior.occupied if prior else 0
        history = []
        for offset in range(7):
            day = start + timedelta(days=offset)
            occupied = len(pallets) if day == today else snapshots.get(day, occupied)
            history.append({"date": day.isoformat(), "occupied": occupied, "free": CAPACITY - occupied})
        return Response({
            "capacity": CAPACITY, "occupied": len(pallets), "free": CAPACITY - len(pallets),
            "history": history, "pallets": pallets,
        })


class UsersView(APIView):
    permission_classes = [IsAuthenticated, UserAccess]

    def get(self, request):
        return Response(UserSerializer(User.objects.order_by("username"), many=True).data)

    def post(self, request):
        form = AccountSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        try:
            user = form.save()
        except IntegrityError as error:
            raise Conflict("That username is already in use.") from error
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class UserView(APIView):
    permission_classes = [IsAuthenticated, UserAccess]

    def patch(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        form = AccountSerializer(target, data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        return Response(UserSerializer(form.save()).data)
