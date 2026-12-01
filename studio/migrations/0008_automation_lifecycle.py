from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("studio", "0007_automationrule")]
    operations = [
        migrations.AddField(model_name="automationrule", name="status", field=models.CharField(max_length=24, default="draft")),
        migrations.AddConstraint(model_name="automationrule", constraint=models.CheckConstraint(condition=models.Q(status__in=["draft", "pending_deployment", "cancelled"]), name="rp_rule_valid_status")),
        migrations.CreateModel(name="AutomationAudit", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("rule_id", models.UUIDField(db_index=True)),
            ("action", models.CharField(max_length=24)),
            ("snapshot", models.JSONField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
        ]),
    ]
