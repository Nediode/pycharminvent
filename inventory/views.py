from django.shortcuts import render

# Create your views here.
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView, TemplateView, View, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.db.models import Q, Count
from django.utils import timezone
from django.http import HttpResponseRedirect
from .models import Equipment, Category, EquipmentLog, Employee, EquipmentRequest
from .forms import EquipmentForm, CheckoutForm, EmployeeForm, EquipmentRequestForm
from .utils import generate_qr_code
import openpyxl
from django.http import HttpResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.decorators import method_decorator
from django.db.models import Q, Count, Sum
from .models import Equipment, Category, EquipmentLog, Employee, EquipmentRequest, InventoryAudit, InventoryAuditItem
import os
from django.http import JsonResponse
import json

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'inventory/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_equipment'] = Equipment.objects.count()
        context['in_use_count'] = Equipment.objects.filter(status='in_use').count()
        context['in_stock_count'] = Equipment.objects.filter(status='in_stock').count()
        context['recent_logs'] = EquipmentLog.objects.select_related('equipment', 'user').order_by('-timestamp')[:10]
        context['pending_requests'] = EquipmentRequest.objects.filter(status='pending').count()

        categories = Category.objects.annotate(equip_count=Count('equipment'))
        context['category_labels'] = [c.name for c in categories]
        context['category_data'] = [c.equip_count for c in categories]
        return context

    def get(self, request, *args, **kwargs):
        if request.GET.get('admin_access') == 'denied':
            messages.warning(request, 'Доступ в административную панель запрещен. Требуются права суперпользователя.')
        return super().get(request, *args, **kwargs)


class EquipmentListView(LoginRequiredMixin, ListView):
    model = Equipment
    template_name = 'inventory/equipment_list.html'
    context_object_name = 'equipment_list'
    paginate_by = 15

    def get_queryset(self):
        queryset = super().get_queryset()

        # Поиск по тексту
        query = self.request.GET.get('q')
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) |
                Q(inventory_number__icontains=query) |
                Q(serial_number__icontains=query)
            )

        # Фильтр по статусу
        status_filter = self.request.GET.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        # Фильтр по категории
        category_filter = self.request.GET.get('category')
        if category_filter:
            queryset = queryset.filter(category_id=category_filter)

        # Фильтр по сотруднику
        employee_filter = self.request.GET.get('employee')
        if employee_filter:
            queryset = queryset.filter(responsible_employee_id=employee_filter)

        return queryset.select_related('category', 'responsible_employee').order_by('name')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Передаем списки для фильтров
        context['categories'] = Category.objects.all()
        context['employees'] = Employee.objects.filter(is_active=True)
        context['status_choices'] = Equipment.STATUS_CHOICES
        # Сохраняем текущие фильтры
        context['current_status'] = self.request.GET.get('status', '')
        context['current_category'] = self.request.GET.get('category', '')
        context['current_employee'] = self.request.GET.get('employee', '')
        context['current_q'] = self.request.GET.get('q', '')
        return context
class EquipmentDetailView(LoginRequiredMixin, DetailView):
    model = Equipment
    template_name = 'inventory/equipment_detail.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['logs'] = self.object.logs.select_related('user', 'new_responsible_employee').order_by('-timestamp')[
            :20]
        return context


class EquipmentCreateView(LoginRequiredMixin, CreateView):
    model = Equipment
    form_class = EquipmentForm
    template_name = 'inventory/equipment_form.html'
    success_url = reverse_lazy('equipment-list')

    def form_valid(self, form):
        response = super().form_valid(form)

        # Генерируем QR-код
        try:
            generate_qr_code(self.object)
            self.object.save()
        except Exception as e:
            messages.warning(self.request, f"Оборудование создано, но QR-код не сгенерирован: {e}")

        EquipmentLog.objects.create(
            equipment=self.object,
            user=self.request.user,
            action='update',
            new_status=self.object.status,
            notes="Создание нового оборудования"
        )
        messages.success(self.request, f"Оборудование '{self.object.name}' успешно добавлено!")
        return response


class EquipmentUpdateView(LoginRequiredMixin, UpdateView):
    model = Equipment
    form_class = EquipmentForm
    template_name = 'inventory/equipment_form.html'
    success_url = reverse_lazy('equipment-list')

    def form_valid(self, form):
        old_instance = Equipment.objects.get(pk=self.object.pk)
        response = super().form_valid(form)

        changes = []
        if old_instance.status != form.instance.status:
            changes.append(
                f"Статус изменен с '{old_instance.get_status_display()}' на '{form.instance.get_status_display()}'")
        if old_instance.responsible_employee != form.instance.responsible_employee:
            changes.append(f"Ответственный изменен на {form.instance.responsible_employee}")
        if old_instance.location != form.instance.location:
            changes.append(f"Местоположение изменено на '{form.instance.location}'")

        if changes:
            EquipmentLog.objects.create(
                equipment=self.object,
                user=self.request.user,
                action='update',
                old_status=old_instance.status,
                new_status=form.instance.status,
                notes="; ".join(changes)
            )

        # Обновляем QR-код (опционально, если изменились данные)
        if old_instance.inventory_number != form.instance.inventory_number:
            try:
                generate_qr_code(self.object)
                self.object.save()
            except Exception:
                pass

        messages.success(self.request, f"Оборудование '{self.object.name}' обновлено!")
        return response


class CheckoutView(LoginRequiredMixin, View):
    template_name = 'inventory/checkout_form.html'

    def get(self, request, pk):
        equipment = get_object_or_404(Equipment, pk=pk)
        form = CheckoutForm(initial={'new_status': 'in_use'})
        return render(request, self.template_name, {'form': form, 'equipment': equipment})

    def post(self, request, pk):
        equipment = get_object_or_404(Equipment, pk=pk)
        form = CheckoutForm(request.POST)
        if form.is_valid():
            action_type = 'checkout' if form.cleaned_data['action_type'] == 'out' else 'checkin'
            new_status = 'in_use' if action_type == 'checkout' else 'in_stock'
            old_employee = equipment.responsible_employee

            equipment.status = new_status

            if action_type == 'checkout':
                equipment.responsible_employee = form.cleaned_data.get('responsible_employee')
            else:
                equipment.responsible_employee = None

            equipment.save()

            EquipmentLog.objects.create(
                equipment=equipment,
                user=request.user,
                action=action_type,
                old_status=equipment.status,
                new_status=new_status,
                old_responsible_employee=old_employee if action_type == 'checkin' else None,
                new_responsible_employee=form.cleaned_data.get('responsible_employee'),
                notes=form.cleaned_data.get('notes', '')
            )

            messages.success(request, f"Операция для '{equipment.name}' выполнена успешно!")
            return redirect('equipment-detail', pk=equipment.pk)

        return render(request, self.template_name, {'form': form, 'equipment': equipment})


class LogListView(LoginRequiredMixin, ListView):
    model = EquipmentLog
    template_name = 'inventory/log_list.html'
    context_object_name = 'logs'
    paginate_by = 25
    ordering = ['-timestamp']

    def get_queryset(self):
        return super().get_queryset().select_related('equipment', 'user', 'new_responsible_employee')


class CategoryListView(LoginRequiredMixin, ListView):
    model = Category
    template_name = 'inventory/category_list.html'
    context_object_name = 'categories'


# Сотрудники

class EmployeeListView(LoginRequiredMixin, ListView):
    model = Employee
    template_name = 'inventory/employee_list.html'
    context_object_name = 'employees'

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get('q')
        if query:
            queryset = queryset.filter(
                Q(last_name__icontains=query) |
                Q(first_name__icontains=query) |
                Q(middle_name__icontains=query) |
                Q(department__icontains=query)
            )
        return queryset.order_by('last_name', 'first_name')


class EmployeeCreateView(LoginRequiredMixin, CreateView):
    model = Employee
    form_class = EmployeeForm
    template_name = 'inventory/employee_form.html'
    success_url = reverse_lazy('employee-list')

    def form_valid(self, form):
        messages.success(self.request, f"Сотрудник '{form.instance.get_full_name()}' добавлен!")
        return super().form_valid(form)


class EmployeeUpdateView(LoginRequiredMixin, UpdateView):
    model = Employee
    form_class = EmployeeForm
    template_name = 'inventory/employee_form.html'
    success_url = reverse_lazy('employee-list')

    def form_valid(self, form):
        messages.success(self.request, f"Данные сотрудника '{form.instance.get_full_name()}' обновлены!")
        return super().form_valid(form)


# Заявки

class EquipmentRequestCreateView(LoginRequiredMixin, CreateView):
    model = EquipmentRequest
    form_class = EquipmentRequestForm
    template_name = 'inventory/request_form.html'
    success_url = reverse_lazy('equipment-list')

    def form_valid(self, form):
        form.instance.requested_by = self.request.user
        # Если пользователь связан с сотрудником, заполняем автоматически
        try:
            employee = Employee.objects.get(user=self.request.user)
            form.instance.employee = employee
        except Employee.DoesNotExist:
            pass
        messages.success(self.request, "Заявка отправлена на рассмотрение!")
        return super().form_valid(form)


class EquipmentRequestListView(LoginRequiredMixin, ListView):
    model = EquipmentRequest
    template_name = 'inventory/request_list.html'
    context_object_name = 'requests'
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().select_related('equipment', 'employee', 'requested_by')
        # Обычный пользователь видит только свои заявки
        if not self.request.user.is_superuser:
            try:
                employee = Employee.objects.get(user=self.request.user)
                queryset = queryset.filter(employee=employee)
            except Employee.DoesNotExist:
                queryset = queryset.filter(requested_by=self.request.user)
        return queryset.order_by('-request_date')


class EquipmentRequestProcessView(LoginRequiredMixin, UserPassesTestMixin, View):
    # Обработка заявки (только для администраторов)

    def test_func(self):
        return self.request.user.is_superuser

    def post(self, request, pk):
        equipment_request = get_object_or_404(EquipmentRequest, pk=pk)
        action = request.POST.get('action')

        if action == 'approve':
            equipment_request.status = 'approved'
            equipment_request.processed_by = request.user
            equipment_request.processed_date = timezone.now()
            equipment_request.save()
            messages.success(request, f"Заявка №{equipment_request.id} одобрена!")

        elif action == 'reject':
            equipment_request.status = 'rejected'
            equipment_request.processed_by = request.user
            equipment_request.processed_date = timezone.now()
            equipment_request.save()
            messages.warning(request, f"Заявка №{equipment_request.id} отклонена!")

        elif action == 'complete':
            equipment_request.status = 'completed'
            equipment_request.processed_by = request.user
            equipment_request.processed_date = timezone.now()
            equipment_request.save()

            # Выдаем оборудование сотруднику
            equipment = equipment_request.equipment
            equipment.status = 'in_use'
            equipment.responsible_employee = equipment_request.employee
            equipment.save()

            EquipmentLog.objects.create(
                equipment=equipment,
                user=request.user,
                action='checkout',
                new_status='in_use',
                new_responsible_employee=equipment_request.employee,
                notes=f"Выдано по заявке №{equipment_request.id}"
            )
            messages.success(request, f"Оборудование выдано {equipment_request.employee}!")

        return redirect('request-list')

class ExportExcelView(LoginRequiredMixin, View):
    #Экспорт списка оборудования в Excel

    def get(self, request):
        # Создаем новую книгу Excel
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Оборудование"

        # Стили для заголовков
        header_font = openpyxl.styles.Font(bold=True, color="FFFFFF")
        header_fill = openpyxl.styles.PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")

        # Заголовки
        headers = [
            '№', 'Название', 'Инв. номер', 'Серийный номер',
            'Категория', 'Статус', 'Сотрудник', 'Отдел',
            'Местоположение', 'Дата покупки', 'Стоимость', 'Примечания'
        ]

        # Применяем стили к заголовкам
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment

        # Получаем данные с учетом фильтров
        queryset = Equipment.objects.select_related('category', 'responsible_employee')

        # Применяем те же фильтры, что и в списке
        status_filter = request.GET.get('status')
        category_filter = request.GET.get('category')
        search_query = request.GET.get('q')

        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if category_filter:
            queryset = queryset.filter(category_id=category_filter)
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) |
                Q(inventory_number__icontains=search_query) |
                Q(serial_number__icontains=search_query)
            )

        queryset = queryset.order_by('name')

        # Заполняем данными
        for row, eq in enumerate(queryset, 2):
            employee_name = str(eq.responsible_employee) if eq.responsible_employee else '-'
            employee_dept = eq.responsible_employee.department if eq.responsible_employee else '-'

            data = [
                row - 1,
                eq.name,
                eq.inventory_number,
                eq.serial_number or '-',
                str(eq.category) if eq.category else '-',
                eq.get_status_display(),
                employee_name,
                employee_dept,
                eq.location or '-',
                eq.purchase_date.strftime('%d.%m.%Y') if eq.purchase_date else '-',
                float(eq.cost) if eq.cost else 0,
                eq.notes or '-'
            ]
            for col, value in enumerate(data, 1):
                ws.cell(row=row, column=col, value=value)

        # Автоширина колонок
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width

        # Создаем статистику на втором листе
        ws2 = wb.create_sheet("Статистика")

        stats = [
            ['Показатель', 'Значение'],
            ['Всего оборудования', Equipment.objects.count()],
            ['На складе', Equipment.objects.filter(status='in_stock').count()],
            ['Используется', Equipment.objects.filter(status='in_use').count()],
            ['На обслуживании', Equipment.objects.filter(status='maintenance').count()],
            ['Списано', Equipment.objects.filter(status='written_off').count()],
            ['', ''],
            ['Общая стоимость (используемое)',
             Equipment.objects.filter(status='in_use', cost__isnull=False).aggregate(
                 total=Sum('cost'))['total'] or 0],
            ['Общая стоимость (на складе)',
             Equipment.objects.filter(status='in_stock', cost__isnull=False).aggregate(
                 total=Sum('cost'))['total'] or 0],
        ]

        for row, (label, value) in enumerate(stats, 1):
            ws2.cell(row=row, column=1, value=label).font = openpyxl.styles.Font(bold=True)
            ws2.cell(row=row, column=2, value=value)

        # Подготавливаем HTTP-ответ
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename=inventory_report.xlsx'

        wb.save(response)
        return response


class ScannerView(LoginRequiredMixin, TemplateView):
    template_name = 'inventory/scanner.html'


class PrintLabelsView(LoginRequiredMixin, ListView):
    model = Equipment
    template_name = 'inventory/print_labels.html'
    context_object_name = 'equipment_list'

    def get_queryset(self):
        # Печатаем только то, что выбрано или отфильтровано
        ids = self.request.GET.getlist('ids')
        if ids:
            return Equipment.objects.filter(pk__in=ids)
        return super().get_queryset()


# Инвентаризация и ее функции

def audit_list(request):
    audits = InventoryAudit.objects.all().order_by('-start_date')
    return render(request, 'inventory/audit_list.html', {'audits': audits})


def audit_create(request):
    if request.method == 'POST':
        name = request.POST.get('name', f"Инвентаризация от {timezone.now().strftime('%d.%m.%Y')}")
        audit = InventoryAudit.objects.create(
            name=name,
            created_by=request.user
        )
        # Добавляем всё оборудование
        for eq in Equipment.objects.all():
            InventoryAuditItem.objects.create(audit=audit, equipment=eq)
        messages.success(request, f"Инвентаризация создана! Добавлено {audit.total_items()} ед.")
        return redirect('audit-detail', audit_id=audit.pk)
    return render(request, 'inventory/audit_create.html')


def audit_detail(request, audit_id):
    audit = get_object_or_404(InventoryAudit, pk=audit_id)
    items = audit.items.select_related('equipment').all()
    return render(request, 'inventory/audit_detail.html', {
        'audit': audit,
        'items': items,
    })


def audit_delete(request, audit_id):
    audit = get_object_or_404(InventoryAudit, pk=audit_id)
    if request.method == 'POST':
        name = audit.name
        audit.delete()
        messages.success(request, f"Инвентаризация '{name}' удалена!")
        return redirect('audit-list')
    return render(request, 'inventory/audit_confirm_delete.html', {'audit': audit})


def audit_check(request, audit_id, item_id):
    if request.method == 'POST':
        item = get_object_or_404(InventoryAuditItem, pk=item_id, audit_id=audit_id)
        item.checked = True
        item.is_present = request.POST.get('is_present') == 'true'
        item.checked_by = request.user
        item.checked_date = timezone.now()
        item.save()
        return redirect('audit-detail', audit_id=audit_id)
    return redirect('audit-detail', audit_id=audit_id)

class ReportView(LoginRequiredMixin, TemplateView):
    template_name = 'inventory/reports.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Статистика по статусам
        status_stats = {}
        for status, label in Equipment.STATUS_CHOICES:
            status_stats[label] = Equipment.objects.filter(status=status).count()
        context['status_stats'] = status_stats

        # Статистика по категориям
        context['category_stats'] = Category.objects.annotate(
            count=Count('equipment')
        ).order_by('-count')

        # Топ сотрудников по оборудованию
        context['top_employees'] = Employee.objects.annotate(
            equip_count=Count('assigned_equipment')
        ).filter(equip_count__gt=0).order_by('-equip_count')[:10]

        # Общая стоимость
        context['total_cost'] = Equipment.objects.filter(
            cost__isnull=False
        ).aggregate(total=Sum('cost'))['total'] or 0

        # Оборудование без QR-кодов
        context['without_qr'] = Equipment.objects.filter(qr_code='').count()

        # Последние движения
        context['recent_logs'] = EquipmentLog.objects.select_related(
            'equipment', 'user'
        ).order_by('-timestamp')[:20]

        return context


class ImportExcelView(LoginRequiredMixin, View):
#Загрузка файла и предпросмотр с сопоставлением колонок
    template_name = 'inventory/import_excel.html'

    def get(self, request):
        return render(request, self.template_name, {
            'step': 1,
            'columns': ['name', 'inventory_number', 'serial_number', 'category', 'location', 'purchase_date', 'cost',
                        'notes']
        })

    def post(self, request):
        excel_file = request.FILES.get('excel_file')
        if not excel_file:
            messages.error(request, 'Файл не выбран!')
            return redirect('import-excel')

        if not excel_file.name.endswith(('.xlsx', '.xls')):
            messages.error(request, 'Поддерживаются только файлы Excel (.xlsx, .xls)!')
            return redirect('import-excel')

        try:
            # Сохраняем файл временно
            import tempfile
            import os

            temp_dir = tempfile.gettempdir()
            file_path = os.path.join(temp_dir, f'import_{request.user.id}_{excel_file.name}')

            with open(file_path, 'wb+') as f:
                for chunk in excel_file.chunks():
                    f.write(chunk)

            # Читаем первые 10 строк для предпросмотра
            wb = openpyxl.load_workbook(file_path, read_only=True)
            ws = wb.active

            preview_rows = []
            headers = []

            for i, row in enumerate(ws.iter_rows(max_row=11, values_only=True)):
                row_data = [str(cell) if cell is not None else '' for cell in row]
                if i == 0:
                    headers = row_data
                else:
                    preview_rows.append(row_data)

            wb.close()

            # Сохраняем путь к файлу и заголовки в сессии
            request.session['import_file_path'] = file_path
            request.session['import_headers'] = headers
            request.session['import_total_rows'] = len(preview_rows)
            request.session['import_file_name'] = excel_file.name

            return render(request, self.template_name, {
                'step': 2,
                'headers': headers,
                'preview_rows': preview_rows,
                'file_name': excel_file.name,
                'columns': [
                    {'value': 'name', 'label': 'Наименование'},
                    {'value': 'inventory_number', 'label': 'Инвентарный номер'},
                    {'value': 'serial_number', 'label': 'Серийный номер'},
                    {'value': 'category', 'label': 'Категория'},
                    {'value': 'location', 'label': 'Местоположение'},
                    {'value': 'purchase_date', 'label': 'Дата покупки'},
                    {'value': 'cost', 'label': 'Стоимость'},
                    {'value': 'notes', 'label': 'Примечания'},
                    {'value': 'skip', 'label': '-- Пропустить --'},
                ]
            })

        except Exception as e:
            messages.error(request, f'Ошибка при чтении файла: {str(e)}')
            return redirect('import-excel')


class ImportExcelProcessView(LoginRequiredMixin, View):
#Импорт с сопоставлением колонок, потоковой обработкой и логированием

    def post(self, request):
        file_path = request.session.get('import_file_path')
        headers = request.session.get('import_headers')

        if not file_path or not os.path.exists(file_path):
            messages.error(request, 'Файл не найден. Загрузите заново.')
            return redirect('import-excel')

        # Получаем сопоставление колонок из формы
        mapping = {}
        field_list = ['name', 'inventory_number', 'serial_number', 'category',
                      'location', 'purchase_date', 'cost', 'notes']

        for field in field_list:
            col_index = request.POST.get(f'map_{field}')
            if col_index and col_index != 'skip':
                mapping[field] = int(col_index)

        if 'name' not in mapping or 'inventory_number' not in mapping:
            messages.error(request, 'Поля "Наименование" и "Инвентарный номер" обязательны!')
            return redirect('import-excel')

        try:
            # Потоковое чтение (read_only=True — не загружает весь файл в память)
            wb = openpyxl.load_workbook(file_path, read_only=True)
            ws = wb.active

            imported = 0
            skipped = 0
            errors = []
            imported_equipment = []

            for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                if not row or not any(row):
                    continue

                try:
                    # Извлекаем данные согласно сопоставлению
                    data = {}
                    for field, col_idx in mapping.items():
                        if col_idx < len(row) and row[col_idx] is not None:
                            data[field] = str(row[col_idx]).strip()
                        else:
                            data[field] = ''

                    if not data.get('name'):
                        continue

                    inv_number = data.get('inventory_number', '')

                    # Проверка на дубликат
                    if inv_number and Equipment.objects.filter(inventory_number=inv_number).exists():
                        skipped += 1
                        continue

                    # Создаём или находим категорию
                    category = None
                    category_name = data.get('category', '')
                    if category_name:
                        category, _ = Category.objects.get_or_create(name=category_name)

                    # Парсим дату
                    purchase_date = None
                    if data.get('purchase_date'):
                        try:
                            from datetime import datetime
                            purchase_date = datetime.strptime(data['purchase_date'], '%d.%m.%Y').date()
                        except:
                            try:
                                purchase_date = datetime.strptime(data['purchase_date'], '%Y-%m-%d').date()
                            except:
                                pass

                    # Парсим стоимость
                    cost = None
                    if data.get('cost'):
                        try:
                            cost = float(data['cost'].replace(',', '.').replace(' ', ''))
                        except:
                            pass

                    # Создаём оборудование
                    equipment = Equipment.objects.create(
                        name=data['name'],
                        inventory_number=inv_number or f'IMP-{row_num}',
                        serial_number=data.get('serial_number', ''),
                        category=category,
                        location=data.get('location', ''),
                        purchase_date=purchase_date,
                        cost=cost,
                        notes=data.get('notes', ''),
                        status='in_stock'
                    )

                    # Генерируем QR-код
                    try:
                        from .utils import generate_qr_code
                        generate_qr_code(equipment)
                        equipment.save()
                    except:
                        pass

                    imported_equipment.append(equipment)
                    imported += 1

                except Exception as e:
                    errors.append(f'Строка {row_num}: {str(e)}')

            wb.close()


            # Логирование импорта — отдельная запись для каждого оборудования
            if imported > 0:
                for equipment in imported_equipment:
                    EquipmentLog.objects.create(
                        equipment=equipment,
                        user=request.user,
                        action='import',
                        new_status='in_stock',
                        notes=f'Импортировано из Excel-файла. Файл: {request.session.get("import_file_name", "неизвестен")}'
                    )

            # Удаляем временный файл
            try:
                os.remove(file_path)
            except:
                pass

            # Очищаем сессию
            request.session.pop('import_file_path', None)
            request.session.pop('import_headers', None)

            if imported > 0:
                messages.success(request,
                                 f'✅ Успешно импортировано: {imported} записей. Пропущено (дубликаты): {skipped}.')
            if errors:
                messages.warning(request, f'⚠️ Ошибки при импорте: {"; ".join(errors[:3])}')
            if imported == 0 and skipped == 0:
                messages.error(request,
                               '❌ Не удалось импортировать ни одной записи. Проверьте формат файла и сопоставление колонок.')

        except Exception as e:
            messages.error(request, f'Ошибка при обработке файла: {str(e)}')

        return redirect('equipment-list')