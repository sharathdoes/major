from django.contrib.auth.models import User


def get_or_create_local_user():
    user = User.objects.first()
    if user:
        return user
    user, _ = User.objects.get_or_create(
        username="local-user",
        defaults={"email": "local@example.com"},
    )
    return user
