from django.urls import path
from . import views

urlpatterns = [
    path('', views.DashboardView.as_view(), name='dashboard'),
    path('equipment/', views.EquipmentListView.as_view(), name='equipment-list'),
    path('equipment/<int:pk>/', views.EquipmentDetailView.as_view(), name='equipment-detail'),
    path('equipment/create/', views.EquipmentCreateView.as_view(), name='equipment-create'),
    path('equipment/<int:pk>/update/', views.EquipmentUpdateView.as_view(), name='equipment-update'),
    path('equipment/<int:pk>/checkout/', views.CheckoutView.as_view(), name='equipment-checkout'),
    path('categories/', views.CategoryListView.as_view(), name='category-list'),
    path('logs/', views.LogListView.as_view(), name='log-list'),
    path('categories/create/', views.category_create_ajax, name='category-create'),
]