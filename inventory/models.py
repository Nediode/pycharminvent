from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Employee(models.Model):
    #Сотрудник организации (не обязательно пользователь системы)
    first_name = models.CharField(max_length=100, verbose_name="Имя")
    last_name = models.CharField(max_length=100, verbose_name="Фамилия")
    middle_name = models.CharField(max_length=100, blank=True, verbose_name="Отчество")
    email = models.EmailField(blank=True, verbose_name="Email")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Телефон")
    position = models.CharField(max_length=100, blank=True, verbose_name="Должность")
    department = models.CharField(max_length=100, blank=True, verbose_name="Отдел")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Пользователь системы",
        help_text="Связь с учетной записью для входа в систему"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Сотрудник"
        verbose_name_plural = "Сотрудники"
        ordering = ['last_name', 'first_name']

    def __str__(self):
        if self.middle_name:
            return f"{self.last_name} {self.first_name} {self.middle_name}"
        return f"{self.last_name} {self.first_name}"

    def get_full_name(self):
        if self.middle_name:
            return f"{self.last_name} {self.first_name} {self.middle_name}"
        return f"{self.last_name} {self.first_name}"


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

    # Новое: ответственный сотрудник (Employee вместо User)
    responsible_employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Ответственный сотрудник",
        related_name='assigned_equipment'
    )
    # Оставляем для совместимости
    responsible = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Ответственный пользователь",
        related_name='assigned_equipment_old'
    )

    location = models.CharField(max_length=100, blank=True, verbose_name="Местоположение")
    purchase_date = models.DateField(null=True, blank=True, verbose_name="Дата покупки")
    cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Стоимость")
    image = models.ImageField(upload_to='equipment_images/', blank=True, null=True, verbose_name="Изображение")
    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, null=True, verbose_name="QR-код")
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
        ('import', 'Импорт из Excel'),
    )

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='logs')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="Пользователь")
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, verbose_name="Действие")
    old_status = models.CharField(max_length=20, blank=True, verbose_name="Старый статус")
    new_status = models.CharField(max_length=20, blank=True, verbose_name="Новый статус")
    old_responsible = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='old_logs', verbose_name="Старый отв. пользователь"
    )
    new_responsible = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='new_logs', verbose_name="Новый отв. пользователь"
    )
    old_responsible_employee = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='old_logs', verbose_name="Старый отв. сотрудник"
    )
    new_responsible_employee = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='new_logs', verbose_name="Новый отв. сотрудник"
    )
    timestamp = models.DateTimeField(default=timezone.now, verbose_name="Время")
    notes = models.TextField(blank=True, verbose_name="Примечания")

    def __str__(self):
        return f"{self.equipment} - {self.action} в {self.timestamp}"

    class Meta:
        verbose_name = "Лог оборудования"
        verbose_name_plural = "Логи оборудования"
        ordering = ['-timestamp']


class EquipmentRequest(models.Model):
    #Заявка на получение оборудования
    STATUS_CHOICES = (
        ('pending', 'На рассмотрении'),
        ('approved', 'Одобрена'),
        ('rejected', 'Отклонена'),
        ('completed', 'Выполнена'),
    )

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, verbose_name="Оборудование")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, verbose_name="Сотрудник")
    requested_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="Запросил")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Статус")
    request_date = models.DateTimeField(auto_now_add=True, verbose_name="Дата запроса")
    processed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='processed_requests', verbose_name="Обработал"
    )
    processed_date = models.DateTimeField(null=True, blank=True, verbose_name="Дата обработки")
    notes = models.TextField(blank=True, verbose_name="Примечания")

    class Meta:
        verbose_name = "Заявка на оборудование"
        verbose_name_plural = "Заявки на оборудование"
        ordering = ['-request_date']

    def __str__(self):
        return f"Заявка №{self.id} - {self.equipment.name} ({self.get_status_display()})"

class InventoryAudit(models.Model):
    #Инвентаризационная сверка
    name = models.CharField(max_length=200, verbose_name="Название проверки")
    start_date = models.DateTimeField(auto_now_add=True, verbose_name="Дата начала")
    end_date = models.DateTimeField(null=True, blank=True, verbose_name="Дата завершения")
    completed = models.BooleanField(default=False, verbose_name="Завершена")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="Создал")
    notes = models.TextField(blank=True, verbose_name="Примечания")

    class Meta:
        verbose_name = "Инвентаризация"
        verbose_name_plural = "Инвентаризации"
        ordering = ['-start_date']

    def __str__(self):
        return f"Инвентаризация от {self.start_date.strftime('%d.%m.%Y')}"

    def total_items(self):
        return self.items.count()

    def checked_items(self):
        return self.items.filter(checked=True).count()

    def found_items(self):
        return self.items.filter(checked=True, is_present=True).count()

    def missing_items(self):
        return self.items.filter(checked=True, is_present=False).count()

    def progress_percent(self):
        total = self.total_items()
        if total == 0:
            return 0
        return int((self.checked_items() / total) * 100)

class InventoryAuditItem(models.Model):
    #Элемент инвентаризации (привязка оборудования к проверке)
    audit = models.ForeignKey(InventoryAudit, on_delete=models.CASCADE, related_name='items')
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE)
    checked = models.BooleanField(default=False, verbose_name="Проверено")
    is_present = models.BooleanField(default=False, verbose_name="В наличии")
    checked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Проверил")
    checked_date = models.DateTimeField(null=True, blank=True, verbose_name="Дата проверки")
    notes = models.TextField(blank=True, verbose_name="Примечания")

    class Meta:
        verbose_name = "Элемент инвентаризации"
        verbose_name_plural = "Элементы инвентаризации"
        unique_together = ['audit', 'equipment']

    def __str__(self):
        return f"{self.equipment.name} - {'Найден' if self.is_present else 'Отсутствует'}"