from django import forms
from .models import Equipment, Category
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit, Layout, Field, Row, Column
from django.contrib.auth.models import User

class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ['name', 'category', 'inventory_number', 'serial_number',
                 'status', 'responsible', 'location', 'purchase_date', 'cost', 'image', 'notes']
        widgets = {
            'purchase_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            Row(Column('name', css_class='col-md-6'), Column('inventory_number', css_class='col-md-6')),
            Row(Column('category', css_class='col-md-6'), Column('serial_number', css_class='col-md-6')),
            Row(Column('status', css_class='col-md-4'), Column('responsible', css_class='col-md-4'), Column('location', css_class='col-md-4')),
            Row(Column('purchase_date', css_class='col-md-4'), Column('cost', css_class='col-md-4'), Column('image', css_class='col-md-4')),
            'notes',
            Submit('submit', 'Сохранить', css_class='btn btn-primary')
        )

class CheckoutForm(forms.Form):
    ACTION_CHOICES = (('out', 'Выдача (Check-out)'), ('in', 'Возврат (Check-in)'))
    action_type = forms.ChoiceField(choices=ACTION_CHOICES, widget=forms.RadioSelect)
    responsible = forms.ModelChoiceField(queryset=User.objects.all(), required=False, label="Кому выдано")
    notes = forms.CharField(widget=forms.Textarea(attrs={'rows': 2}), required=False, label="Примечание")