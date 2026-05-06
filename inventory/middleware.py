from django.shortcuts import redirect
from django.contrib import messages
from django.utils.deprecation import MiddlewareMixin

from django.shortcuts import redirect


class AdminAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Проверяем, пытается ли пользователь зайти в админку
        if request.path.startswith('/admin/'):
            # Если пользователь не аутентифицирован
            if not request.user.is_authenticated:
                return redirect('login')
            # Если пользователь не суперпользователь
            elif not request.user.is_superuser:
                # Используем простой редирект без сообщений
                return redirect('dashboard')

        response = self.get_response(request)
        return response


class NoCacheMiddleware:
    """Запрещает кэширование страниц после выхода из системы"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Если пользователь не авторизован, запрещаем кэширование
        if not request.user.is_authenticated:
            response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'

        return response