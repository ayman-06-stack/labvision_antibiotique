from django.contrib import admin

from .models import ColonyAnalysis, ColonyResult

admin.site.register([ColonyAnalysis, ColonyResult])
