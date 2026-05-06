from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Название категории")
    description = models.TextField(blank=True, verbose_name="Описание")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"


class Equipment(models.Model):
    STATUS_CHOICES = (
        ('in_stock', 'На складе'),
        ('in_use', 'Используется'),
        ('maintenance', 'На обслуживании'),
        ('written_off', 'Списано'),
    )

    name = models.CharField(max_length=200, verbose_name="Наименование")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, verbose_name="Категория")
    inventory_number = models.CharField(max_length=50, unique=True, verbose_name="Инвентарный номер")
    serial_number = models.CharField(max_length=100, blank=True, verbose_name="Серийный номер")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_stock', verbose_name="Статус")
    responsible = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    verbose_name="Ответственный")
    location = models.CharField(max_length=100, blank=True, verbose_name="Местоположение")
    purchase_date = models.DateField(null=True, blank=True, verbose_name="Дата покупки")
    cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Стоимость")
    image = models.ImageField(upload_to='equipment_images/', blank=True, null=True, verbose_name="Изображение")
    notes = models.TextField(blank=True, verbose_name="Примечания")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.inventory_number})"

    class Meta:
        verbose_name = "Оборудование"
        verbose_name_plural = "Оборудование"


class EquipmentLog(models.Model):
    ACTION_CHOICES = (
        ('checkout', 'Выдача'),
        ('checkin', 'Возврат'),
        ('status_change', 'Изменение статуса'),
        ('update', 'Обновление данных'),
    )

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='logs')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    old_responsible = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='old_logs')
    new_responsible = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='new_logs')
    timestamp = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.equipment} - {self.action} в {self.timestamp}"

    class Meta:
        verbose_name = "Лог оборудования"
        verbose_name_plural = "Логи оборудования"