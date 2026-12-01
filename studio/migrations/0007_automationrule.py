from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import studio.models

class Migration(migrations.Migration):
    dependencies = [("studio","0006_sourcetestdraft"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="AutomationRule", fields=[
            ("id",models.UUIDField(primary_key=True,default=studio.models.uid,editable=False,serialize=False)),
            ("name",models.CharField(max_length=80)),
            ("threshold",models.PositiveIntegerField()),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("updated_at",models.DateTimeField(auto_now=True)),
            ("owner",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[models.CheckConstraint(condition=models.Q(threshold__lte=1000000000),name="rp_rule_threshold_max")]}),
    ]
