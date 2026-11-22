

from django.contrib import admin

from common.constants import DEFAULT_PAGE_SIZE

from .models import (
    Opr,
    OprReserve,
    OprReserveComment,
    OprReserveCompany,
)


class OprReserveCompanyInline(admin.TabularInline):
    model = OprReserveCompany
    extra = 0


class OprReserveCommentInline(admin.TabularInline):
    model = OprReserveComment
    extra = 0
    readonly_fields = ("created_at", "updated_at")


@admin.register(Opr)
class OprAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "project",
        "held_at",
        "responsible",
        "is_active",
    )
    list_filter = ("is_active", "project")
    search_fields = (
        "reference",
        "project__reference",
        "project__name",
        "location",
    )
    readonly_fields = ("created_at", "updated_at")
    list_select_related = ("project", "responsible", "plan_document")
    list_per_page = DEFAULT_PAGE_SIZE


@admin.register(OprReserve)
class OprReserveAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "title",
        "opr",
        "author",
        "responsible",
        "status",
        "planned_resolution_date",
        "is_active",
    )
    list_filter = ("status", "is_active", "opr__project")
    search_fields = (
        "reference",
        "title",
        "description",
        "location_1",
        "location_2",
        "opr__reference",
        "opr__project__reference",
        "opr__project__name",
    )
    readonly_fields = ("created_at", "updated_at")
    list_select_related = (
        "opr",
        "opr__project",
        "author",
        "responsible",
        "status",
        "plan_document",
    )
    list_per_page = DEFAULT_PAGE_SIZE
    inlines = (OprReserveCompanyInline, OprReserveCommentInline)


@admin.register(OprReserveCompany)
class OprReserveCompanyAdmin(admin.ModelAdmin):
    list_display = ("reserve", "company", "is_external")
    list_filter = ("is_external",)
    search_fields = ("reserve__reference", "company__name")
    list_select_related = ("reserve", "company")
    list_per_page = DEFAULT_PAGE_SIZE


@admin.register(OprReserveComment)
class OprReserveCommentAdmin(admin.ModelAdmin):
    list_display = ("reserve", "author", "created_at")
    search_fields = ("reserve__reference", "author__last_name", "body")
    readonly_fields = ("created_at", "updated_at")
    list_select_related = ("reserve", "author")
    list_per_page = DEFAULT_PAGE_SIZE
