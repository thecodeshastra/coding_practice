import django_filters
from employees.models import Employee

class EmployeeFilter(django_filters.FilterSet):
    # id = django_filters.RangeFilter(field_name='id')
    # id_min = django_filters.NumberFilter(field_name='id', lookup_expr='gte')
    # id_max = django_filters.NumberFilter(field_name='id', lookup_expr='lte')
    # # if id is in string
    id_min = django_filters.CharFilter(method='filter_by_id_range', label='ID Minimum')
    id_max = django_filters.CharFilter(method='filter_by_id_range', label='ID Maximum')
    first_name = django_filters.CharFilter(field_name='first_name', lookup_expr='icontains')
    last_name = django_filters.CharFilter(field_name='last_name', lookup_expr='icontains')
    email = django_filters.CharFilter(field_name= 'email', lookup_expr='iexact')
    position = django_filters.CharFilter(field_name= 'position', lookup_expr='iexact')
    hire_date = django_filters.DateFromToRangeFilter()

    class Meta:
        model = Employee
        fields = ['first_name', 'last_name', 'email', 'position', 'hire_date', 'id_min', 'id_max']

    def filter_by_id_range(self, queryset, name, value):
        if name == 'id_min':
            return queryset.filter(id__gte=value)
        elif name == 'id_max':
            return queryset.filter(id__lte=value)
        return queryset