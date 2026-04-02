from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('user', 'Regular User'),
        ('customer', 'Customer'),
        ('agent', 'Agent'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='user')
    phone = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    profile_pic = models.ImageField(upload_to='profiles/', blank=True, null=True)

    def is_agent(self):
        return self.role == 'agent' or self.is_superuser

    def is_customer(self):
        return self.role in ('customer', 'user')

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"