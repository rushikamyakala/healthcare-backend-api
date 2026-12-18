from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import Doctor


class DoctorSerializer(serializers.ModelSerializer):
    created_by = serializers.EmailField(source="created_by.email", read_only=True)
    email = serializers.EmailField(
        validators=[UniqueValidator(
            queryset=Doctor.objects.all(),
            lookup="iexact",
            message="A doctor with this email already exists.",
        )]
    )
    license_number = serializers.CharField(
        max_length=50,
        validators=[UniqueValidator(
            queryset=Doctor.objects.all(),
            lookup="iexact",
            message="A doctor with this license number already exists.",
        )],
    )

    class Meta:
        model = Doctor
        fields = (
            "id", "name", "specialization", "email", "phone", "license_number",
            "years_of_experience", "hospital",
            "created_by", "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def validate_email(self, value):
        return value.strip().lower()

    def validate_license_number(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("License number cannot be blank.")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value


class DoctorSummarySerializer(serializers.ModelSerializer):
    """Compact representation used inside mapping responses."""

    class Meta:
        model = Doctor
        fields = ("id", "name", "specialization", "email", "phone")
