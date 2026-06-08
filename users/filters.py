import django_filters

from users.models import Payment


class PaymentFilter(django_filters.FilterSet):
    course = django_filters.NumberFilter(field_name="course")
    lesson = django_filters.NumberFilter(field_name="lesson")
    payment_method = django_filters.ChoiceFilter(choices=Payment.PAYMENT_METHOD_CHOICES)

    class Meta:
        model = Payment
        fields = ["course", "lesson", "payment_method"]
