"""Distributor CRUD views."""

import os
import uuid

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.models import Distributor


def distributor_list(request):
    """List all distributors."""
    distributors = Distributor.objects.order_by("name")
    return render(
        request, "core/distributor_list.html", {"distributors": distributors}
    )


@require_POST
def distributor_add(request):
    """Create a new distributor."""
    name = request.POST.get("name", "").strip()
    if not name:
        messages.error(request, "يرجى إدخال اسم الموزع.")
        return redirect("core:distributor_list")

    if Distributor.objects.filter(name=name).exists():
        messages.error(request, "هذا الموزع موجود بالفعل.")
        return redirect("core:distributor_list")

    logo_path = _handle_logo_upload(request)
    Distributor.objects.create(name=name, logo_path=logo_path)
    messages.success(request, f"تم إضافة الموزع '{name}' بنجاح.")
    return redirect("core:distributor_list")


@require_POST
def distributor_edit(request, pk):
    """Update distributor name and/or logo."""
    dist = get_object_or_404(Distributor, pk=pk)
    name = request.POST.get("name", "").strip()
    if not name:
        messages.error(request, "يرجى إدخال اسم الموزع.")
        return redirect("core:distributor_list")

    if Distributor.objects.filter(name=name).exclude(pk=pk).exists():
        messages.error(request, "هذا الاسم مستخدم بالفعل لموزع آخر.")
        return redirect("core:distributor_list")

    new_logo = _handle_logo_upload(request)
    if new_logo and dist.logo_path:
        _delete_logo_file(dist.logo_path)
    dist.name = name
    if new_logo:
        dist.logo_path = new_logo
    dist.save()
    messages.success(request, f"تم تعديل الموزع بنجاح.")
    return redirect("core:distributor_list")


@require_POST
def distributor_delete(request, pk):
    """Delete a distributor."""
    dist = get_object_or_404(Distributor, pk=pk)
    if dist.logo_path:
        _delete_logo_file(dist.logo_path)
    name = dist.name
    dist.delete()
    messages.success(request, f"تم حذف الموزع '{name}' بنجاح.")
    return redirect("core:distributor_list")


def api_distributor_list(request):
    """JSON list of distributors for AJAX dropdowns."""
    data = list(Distributor.objects.order_by("name").values("id", "name"))
    return JsonResponse(data, safe=False)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

LOGO_DIR = os.path.join(settings.BASE_DIR, "Z_Files", "images")


def _handle_logo_upload(request):
    """Save uploaded logo file and return its path, or None."""
    logo_file = request.FILES.get("logo")
    if not logo_file:
        return None
    os.makedirs(LOGO_DIR, exist_ok=True)
    ext = os.path.splitext(logo_file.name)[1]
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = os.path.join(LOGO_DIR, filename)
    with open(dest, "wb") as f:
        for chunk in logo_file.chunks():
            f.write(chunk)
    return dest


def _delete_logo_file(logo_path):
    """Safely delete a logo file from disk."""
    if logo_path and os.path.isfile(logo_path):
        try:
            os.remove(logo_path)
        except OSError:
            pass
