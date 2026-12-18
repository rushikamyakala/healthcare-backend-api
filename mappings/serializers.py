from rest_framework import serializers

from doctors.models import Doctor
from doctors.serializers import DoctorSummarySerializer
from patients.models import Patient

from .models import PatientDoctorMapping


class PatientDoctorMappingSerializer(serializers.ModelSerializer):
    patient = serializers.PrimaryKeyRelatedField(queryset=Patient.objects.none())
    doctor = serializers.PrimaryKeyRelatedField(queryset=Doctor.objects.all())
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    doctor_details = DoctorSummarySerializer(source="doctor", read_only=True)

    class Meta:
        model = PatientDoctorMapping
        fields = ("id", "patient", "patient_name", "doctor", "doctor_details", "notes", "created_at")
        read_only_fields = ("id", "created_at")
        validators = []  # duplicate check handled in validate() for a clearer message

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            # Users may only assign doctors to *their own* patients. Anything
            # else is reported as "does not exist" so IDs aren't leaked.
            self.fields["patient"].queryset = Patient.objects.filter(created_by=request.user)

    def validate(self, attrs):
        if PatientDoctorMapping.objects.filter(
            patient=attrs["patient"], doctor=attrs["doctor"]
        ).exists():
            raise serializers.ValidationError(
                {"non_field_errors": ["This doctor is already assigned to this patient."]}
            )
        return attrs


class AssignedDoctorSerializer(serializers.ModelSerializer):
    """One row of GET /api/mappings/<patient_id>/."""

    mapping_id = serializers.IntegerField(source="id", read_only=True)
    doctor = DoctorSummarySerializer(read_only=True)
    assigned_at = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = PatientDoctorMapping
        fields = ("mapping_id", "doctor", "notes", "assigned_at")
