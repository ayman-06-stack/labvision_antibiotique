from django.contrib import admin

from .models import ColonyAnalysis, ColonyResult


class ColonyResultInline(admin.TabularInline):
    model = ColonyResult
    extra = 0


@admin.register(ColonyAnalysis)
class ColonyAnalysisAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "total", "status", "created_at")
    list_filter = ("status", "created_at", "user")
    search_fields = ("user__username",)
    date_hierarchy = "created_at"
    inlines = [ColonyResultInline]
