from django.contrib import admin

# Register your models here.
from .models import ChatMessage,GenerateImage

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('session_id', 'role', 'message', 'timestamp')
    list_filter = ('role', 'timestamp')
    search_fields = ('message','session_id')

@admin.register(GenerateImage)
class GenerateImageAdmin(admin.ModelAdmin):
    list_display = ('session_id', 'image', 'message', 'timestamp')
    list_filter = ('timestamp',)
    search_fields = ('message','session_id')
    readonly_fields = ('image','timestamp')