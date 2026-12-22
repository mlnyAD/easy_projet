from django.contrib import admin

from .models import CommercialVersion


@admin.register(CommercialVersion)
class CommercialVersionAdmin(admin.ModelAdmin):
    list_display = ("version", "released_on", "created_by")
    search_fields = ("version", "changes")
