from .models import EquipmentRequest

def pending_requests_count(request):
    if request.user.is_authenticated and request.user.is_superuser:
        return {'pending_requests': EquipmentRequest.objects.filter(status='pending').count()}
    return {'pending_requests': 0}