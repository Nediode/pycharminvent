from django.contrib import admin
from .models import Category, Equipment, EquipmentLog, Employee, EquipmentRequest

@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('last_name', 'first_name', 'middle_name', 'position', 'department', 'is_active')
    list_filter = ('department', 'is_active')
    search_fields = ('last_name', 'first_name', 'middle_name')

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)

@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'inventory_number', 'category', 'status', 'responsible_employee', 'location')
    list_filter = ('status', 'category', 'location')
    search_fields = ('name', 'inventory_number', 'serial_number')

@admin.register(EquipmentLog)
class EquipmentLogAdmin(admin.ModelAdmin):
    list_display = ('equipment', 'action', 'user', 'timestamp')
    list_filter = ('action', 'timestamp')

@admin.register(EquipmentRequest)
class EquipmentRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'equipment', 'employee', 'status', 'request_date')
    list_filter = ('status', 'request_date')