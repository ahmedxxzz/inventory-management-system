"""Password gate view for protected pages."""

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render


def password_gate(request):
    """Show password form, verify, and redirect to the originally requested page."""
    if request.method == "POST":
        entered = request.POST.get("password", "")
        if entered == settings.IMS_PASSWORD:
            request.session["ims_unlocked"] = True
            next_url = request.session.pop("ims_next", "/")
            return redirect(next_url)
        messages.error(request, "كلمة المرور غير صحيحة")
    return render(request, "core/password_gate.html")
