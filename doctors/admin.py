from django.contrib import admin

from .models import Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "specialization", "email", "license_number", "years_of_experience")
    list_filter = ("specialization",)
    search_fields = ("name", "email", "license_number")
