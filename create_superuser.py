import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'website2026.settings')
django.setup()

from django.contrib.auth.models import User

# Check if superuser already exists
if User.objects.filter(username='admin').exists():
    print("✓ Superuser 'admin' already exists")
else:
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print("✓ Superuser 'admin' created successfully")

print("\nLogin credentials:")
print("  Username: admin")
print("  Password: admin123")
print("\nAccess admin at: http://127.0.0.1:8000/admin")
