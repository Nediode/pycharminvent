from django import forms
from .models import Equipment, Category, Employee, EquipmentRequest
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit, Layout, Row, Column, Field


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ['name', 'category', 'inventory_number', 'serial_number',
                 'status', 'responsible_employee', 'location', 'purchase_date',
                 'cost', 'image', 'notes']
        widgets = {
            'purchase_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }
        labels = {
            'responsible_employee': 'Ответственный сотрудник',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            Row(
                Column('name', css_class='col-md-6'),
                Column('inventory_number', css_class='col-md-6')
            ),
            Row(
                Column('category', css_class='col-md-6'),
                Column('serial_number', css_class='col-md-6')
            ),
            Row(
                Column('status', css_class='col-md-4'),
                Column('responsible_employee', css_class='col-md-4'),
                Column('location', css_class='col-md-4')
            ),
            Row(
                Column('purchase_date', css_class='col-md-4'),
                Column('cost', css_class='col-md-4'),
                Column('image', css_class='col-md-4')
            ),
            'notes',
            Submit('submit', 'Сохранить', css_class='btn btn-primary')
        )


class CheckoutForm(forms.Form):
    ACTION_CHOICES = (('out', 'Выдача (Check-out)'), ('in', 'Возврат (Check-in)'))
    action_type = forms.ChoiceField(choices=ACTION_CHOICES, widget=forms.RadioSelect, label="Тип операции")
    responsible_employee = forms.ModelChoiceField(
        queryset=Employee.objects.filter(is_active=True),
        required=False,
        label="Кому выдано (сотрудник)"
    )
    notes = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 2}),
        required=False,
        label="Примечание"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.add_input(Submit('submit', 'Выполнить', css_class='btn btn-primary'))


class EmployeeForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = ['last_name', 'first_name', 'middle_name', 'email', 'phone',
                  'position', 'department', 'is_active', 'user']
        labels = {
            'last_name': 'Фамилия',
            'first_name': 'Имя',
            'middle_name': 'Отчество',
            'user': 'Привязать пользователя системы',
        }
        widgets = {
            'user': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            Row(
                Column('last_name', css_class='col-md-4'),
                Column('first_name', css_class='col-md-4'),
                Column('middle_name', css_class='col-md-4')
            ),
            Row(
                Column('email', css_class='col-md-6'),
                Column('phone', css_class='col-md-6')
            ),
            Row(
                Column('position', css_class='col-md-6'),
                Column('department', css_class='col-md-6')
            ),
            Row(
                Column('user', css_class='col-md-6'),
                Column('is_active', css_class='col-md-6')
            ),
            Submit('submit', 'Сохранить', css_class='btn btn-primary')
        )


class EquipmentRequestForm(forms.ModelForm):
    class Meta:
        model = EquipmentRequest
        fields = ['equipment', 'employee', 'notes']
        labels = {
            'equipment': 'Оборудование',
            'employee': 'Сотрудник',
            'notes': 'Примечание',
        }
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 2}),
            'equipment': forms.Select(attrs={'class': 'form-select'}),
            'employee': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            'equipment',
            'employee',
            'notes',
            Submit('submit', 'Отправить заявку', css_class='btn btn-primary')
        )