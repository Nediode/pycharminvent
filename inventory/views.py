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
        query = self.request.GET.get('q')
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) |
                Q(inventory_number__icontains=query) |
                Q(serial_number__icontains=query)
            )
        return queryset.select_related('category', 'responsible_employee').order_by('name')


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


# ============ СОТРУДНИКИ ============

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


# ============ ЗАЯВКИ ============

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
    """Обработка заявки (только для администраторов)"""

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