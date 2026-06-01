from django.urls import path
from . import views

urlpatterns = [
    path('', views.DashboardView.as_view(), name='dashboard'),

    # Оборудование
    path('equipment/', views.EquipmentListView.as_view(), name='equipment-list'),
    path('equipment/<int:pk>/', views.EquipmentDetailView.as_view(), name='equipment-detail'),
    path('equipment/create/', views.EquipmentCreateView.as_view(), name='equipment-create'),
    path('equipment/<int:pk>/update/', views.EquipmentUpdateView.as_view(), name='equipment-update'),
    path('equipment/<int:pk>/checkout/', views.CheckoutView.as_view(), name='equipment-checkout'),

    # Категории
    path('categories/', views.CategoryListView.as_view(), name='category-list'),

    # История
    path('logs/', views.LogListView.as_view(), name='log-list'),

    # Сотрудники
    path('employees/', views.EmployeeListView.as_view(), name='employee-list'),
    path('employees/create/', views.EmployeeCreateView.as_view(), name='employee-create'),
    path('employees/<int:pk>/update/', views.EmployeeUpdateView.as_view(), name='employee-update'),

    # Заявки
    path('requests/', views.EquipmentRequestListView.as_view(), name='request-list'),
    path('requests/create/', views.EquipmentRequestCreateView.as_view(), name='request-create'),
    path('requests/<int:pk>/process/', views.EquipmentRequestProcessView.as_view(), name='request-process'),

    path('equipment/export/', views.ExportExcelView.as_view(), name='equipment-export'),
    path('scanner/', views.ScannerView.as_view(), name='scanner'),
    path('equipment/print-labels/', views.PrintLabelsView.as_view(), name='print-labels'),

    # Инвентаризация

    path('audits/', views.audit_list, name='audit-list'),
    path('audits/create/', views.audit_create, name='audit-create'),
    path('audits/<int:audit_id>/', views.audit_detail, name='audit-detail'),
    path('audits/<int:audit_id>/delete/', views.audit_delete, name='audit-delete'),
    path('audits/<int:audit_id>/check/<int:item_id>/', views.audit_check, name='audit-check'),

    path('reports/', views.ReportView.as_view(), name='reports'),

    path('equipment/import/', views.ImportExcelView.as_view(), name='import-excel'),

    path('equipment/import/', views.ImportExcelView.as_view(), name='import-excel'),
    path('equipment/import/process/', views.ImportExcelProcessView.as_view(), name='import-process'),
    ]