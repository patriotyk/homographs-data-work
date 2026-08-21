from django.contrib import admin
from .models import Homograph, SkippedHomograph

@admin.register(Homograph)
class HomographAdmin(admin.ModelAdmin):
    list_display = ('word', 'assigned_to', 'priority', 'last_edited')
    list_filter = ('assigned_to', 'priority', 'last_edited')
    search_fields = ('word',)


@admin.register(SkippedHomograph)
class SkippedHomographAdmin(admin.ModelAdmin):
    list_display = ('user', 'homograph')
    list_filter = ('user', 'homograph')

