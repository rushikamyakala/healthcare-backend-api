from rest_framework import permissions, viewsets

from core.permissions import IsOwnerOrReadOnly

from .models import Doctor
from .serializers import DoctorSerializer


class DoctorViewSet(viewsets.ModelViewSet):
    """
    CRUD for doctors.

    Doctors form a shared directory: every authenticated user can list and
    view all doctors, but only the user who added a doctor can update or
    delete that record. Supports `?specialization=` and `?search=` filters.
    """

    serializer_class = DoctorSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = Doctor.objects.select_related("created_by")
        specialization = self.request.query_params.get("specialization")
        search = self.request.query_params.get("search")
        if specialization:
            qs = qs.filter(specialization__iexact=specialization.strip())
        if search:
            qs = qs.filter(name__icontains=search.strip())
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
