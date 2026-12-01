import unicodedata

from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import STORAGE_CODES, Pallet, Shuttle, User


class UserSerializer(serializers.ModelSerializer):
    is_managed = serializers.SerializerMethodField()

    def get_is_managed(self, user):
        return settings.PROTECT_DEMO_ACCOUNTS and user.is_demo

    class Meta:
        model = User
        fields = ("id", "username", "role", "is_active", "is_managed")


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        tokens = super().validate(attrs)
        return {"access": tokens["access"], "user": UserSerializer(self.user).data}


class PalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pallet
        fields = ("id", "number", "barcode", "product_name", "quantity", "location", "loaded_at")


class LoadSerializer(serializers.Serializer):
    number = serializers.CharField(max_length=64)
    barcode = serializers.CharField(max_length=64)
    product_name = serializers.CharField(max_length=120)
    quantity = serializers.IntegerField(min_value=1, max_value=2_147_483_647)
    location = serializers.ChoiceField(choices=STORAGE_CODES)


class UnloadSerializer(serializers.Serializer):
    pallet_id = serializers.IntegerField(min_value=1)


class ShuttleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shuttle
        fields = ("identifier", "status", "battery_percentage")


class AccountSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, validators=[UnicodeUsernameValidator()], required=False)
    role = serializers.ChoiceField(choices=[User.Role.AUDITOR, User.Role.TECHNICIAN], required=False)
    password = serializers.CharField(min_length=12, max_length=128, write_only=True, trim_whitespace=False, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate_username(self, value):
        return unicodedata.normalize("NFKC", value)

    def validate(self, attrs):
        target = self.instance
        if target is None:
            missing = {field: "This field is required." for field in ("username", "role", "password") if field not in attrs}
            if missing:
                raise serializers.ValidationError(missing)
        else:
            if settings.PROTECT_DEMO_ACCOUNTS and target.is_demo:
                raise serializers.ValidationError("Hosted demo accounts are managed by deployment settings.")
            if "username" in attrs:
                raise serializers.ValidationError({"username": "Usernames cannot be changed."})
            if target.role == User.Role.ADMIN and ("role" in attrs or attrs.get("is_active") is False):
                raise serializers.ValidationError("Administrators cannot be demoted or deactivated.")
        if "password" in attrs:
            try:
                password_validation.validate_password(attrs["password"], target or User(username=attrs["username"]))
            except DjangoValidationError as error:
                raise serializers.ValidationError({"password": error.messages}) from error
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        fields = list(validated_data)
        if password is not None:
            instance.set_password(password)
            fields.append("password")
        if fields:
            instance.save(update_fields=fields)
        return instance
