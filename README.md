Проект сделан в PyCharm через фреймворк Django. 
Для проверки работы после открытия проекта нужно(команды выполняем в терминале): 
- Создать виртуальное окружение : python -m venv venv |
- И активировать его: venv\Scripts\activate ;
- Для работы нужны установить следующее: pip install django pillow django-crispy-forms crispy-bootstrap5 qrcode[pil] openpyxl
- Затем применить миграции: python manage.py makemigrations и python manage.py migrate ;
- Создайте суперпользователя python manage.py createsuperuser
- Запустить сервер: python manage.py runserver.

