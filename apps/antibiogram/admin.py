from django.contrib import admin

from .models import AntibiogramAnalysis, DiskResult


class DiskResultInline(admin.TabularInline):
    model = DiskResult
    extra = 0


@admin.register(AntibiogramAnalysis)
class AntibiogramAnalysisAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "standard", "status", "created_at")
    list_filter = ("status", "standard", "created_at", "user")
    search_fields = ("user__username",)
    date_hierarchy = "created_at"
    inlines = [DiskResultInline]
