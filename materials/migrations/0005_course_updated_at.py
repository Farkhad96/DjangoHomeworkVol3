from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("materials", "0004_course_price"),
    ]

    operations = [
        migrations.AddField(
            model_name="course",
            name="updated_at",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Дата последнего обновления",
            ),
        ),
    ]
