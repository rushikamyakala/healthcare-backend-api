from django.core.validators import MaxValueValidator
from django.db import models

from core.models import OwnedModel
from core.validators import phone_validator


class Doctor(OwnedModel):
    name = models.CharField(max_length=150)
    specialization = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, validators=[phone_validator])
    license_number = models.CharField(max_length=50, unique=True)
    years_of_experience = models.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(70)]
    )
    hospital = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["specialization"])]

    def __str__(self):
        return f"Dr. {self.name} ({self.specialization})"
