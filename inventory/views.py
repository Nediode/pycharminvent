from django.shortcuts import render

# Create your views here.
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView, TemplateView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.db.models import Q, Count
from django.utils import timezone
from .models import Equipment, Category, EquipmentLog
from .forms import EquipmentForm, CheckoutForm

from django.http import JsonResponse
from django.views.decorators.http import require_POST


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'inventory/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_equipment'] = Equipment.objects.count()
        context['in_use_count'] = Equipment.objects.filter(status='in_use').count()
        context['in_stock_count'] = Equipment.objects.filter(status='in_stock').count()
        context['recent_logs'] = EquipmentLog.objects.select_related('equipment', 'user').order_by('-timestamp')[:10]
        # Данные для графика по категориям (можно передать в Chart.js)
        categories = Category.objects.annotate(equip_count=Count('equipment'))
        context['category_labels'] = [c.name for c in categories]
        context['category_data'] = [c.equip_count for c in categories]
        return context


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
        return queryset.order_by('name')


class EquipmentDetailView(LoginRequiredMixin, DetailView):
    model = Equipment
    template_name = 'inventory/equipment_detail.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['logs'] = self.object.logs.select_related('user').order_by('-timestamp')[:20]
        return context


class EquipmentCreateView(LoginRequiredMixin, CreateView):
    model = Equipment
    form_class = EquipmentForm
    template_name = 'inventory/equipment_form.html'
    success_url = reverse_lazy('equipment-list')

    def form_valid(self, form):
        response = super().form_valid(form)
        # Создаем запись в логе
        EquipmentLog.objects.create(
            equipment=self.object,
            user=self.request.user,
            action='create',
            new_status=self.object.status,
            notes="Создание нового оборудования"
        )
        messages.success(self.request, f"Оборудование {self.object.name} успешно добавлено!")
        return response


class EquipmentUpdateView(LoginRequiredMixin, UpdateView):
    model = Equipment
    form_class = EquipmentForm
    template_name = 'inventory/equipment_form.html'
    success_url = reverse_lazy('equipment-list')

    def form_valid(self, form):
        # Отслеживаем изменения для лога
        old_instance = Equipment.objects.get(pk=self.object.pk)
        response = super().form_valid(form)

        changes = []
        if old_instance.status != form.instance.status:
            changes.append(
                f"Статус изменен с {old_instance.get_status_display()} на {form.instance.get_status_display()}")
        if old_instance.responsible != form.instance.responsible:
            changes.append(f"Ответственный изменен на {form.instance.responsible}")

        if changes:
            EquipmentLog.objects.create(
                equipment=self.object,
                user=self.request.user,
                action='update',
                old_status=old_instance.status,
                new_status=form.instance.status,
                notes="; ".join(changes)
            )
        messages.success(self.request, f"Оборудование {self.object.name} обновлено!")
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

            EquipmentLog.objects.create(
                equipment=equipment,
                user=request.user,
                action=action_type,
                old_status=equipment.status,
                new_status=new_status,
                new_responsible=form.cleaned_data.get('responsible'),
                notes=form.cleaned_data.get('notes', '')
            )

            equipment.status = new_status
            if action_type == 'checkout':
                equipment.responsible = form.cleaned_data.get('responsible')
            else:
                equipment.responsible = None
            equipment.save()

            messages.success(request, f"Операция для {equipment.name} выполнена успешно!")
            return redirect('equipment-detail', pk=equipment.pk)

        return render(request, self.template_name, {'form': form, 'equipment': equipment})


class LogListView(LoginRequiredMixin, ListView):
    model = EquipmentLog
    template_name = 'inventory/log_list.html'
    context_object_name = 'logs'
    paginate_by = 25
    ordering = ['-timestamp']


class CategoryListView(LoginRequiredMixin, ListView):
    model = Category
    template_name = 'inventory/category_list.html'
    context_object_name = 'categories'


@require_POST
def category_create_ajax(request):
    """Создание категории через AJAX"""
    name = request.POST.get('name')
    description = request.POST.get('description', '')

    if name:
        category, created = Category.objects.get_or_create(
            name=name,
            defaults={'description': description}
        )
        if created:
            messages.success(request, f'Категория "{name}" успешно создана')
        else:
            messages.info(request, f'Категория "{name}" уже существует')
    else:
        messages.error(request, 'Название категории обязательно')

    return redirect('category-list')