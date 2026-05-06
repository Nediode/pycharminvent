from django.contrib import admin
from .models import Category, Equipment, EquipmentLog


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'inventory_number', 'category', 'status', 'responsible', 'location')
    list_filter = ('status', 'category', 'location')
    search_fields = ('name', 'inventory_number', 'serial_number')
    readonly_fields = ('created_at', 'updated_at')

    fieldsets = (
        ('Основная информация', {
            'fields': ('name', 'category', 'inventory_number', 'serial_number', 'image')
        }),
        ('Статус и расположение', {
            'fields': ('status', 'responsible', 'location')
        }),
        ('Финансовая информация', {
            'fields': ('purchase_date', 'cost')
        }),
        ('Дополнительно', {
            'fields': ('notes', 'created_at', 'updated_at')
        }),
    )


@admin.register(EquipmentLog)
class EquipmentLogAdmin(admin.ModelAdmin):
    list_display = ('equipment', 'action', 'user', 'timestamp')
    list_filter = ('action', 'timestamp')
    readonly_fields = ('timestamp',)