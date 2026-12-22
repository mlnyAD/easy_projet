

from pathlib import Path
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import models
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from apps.catalogs.models import CatalogValue
from apps.documents.models import DocumentFolder, DocumentVersion
from apps.documents.services import DocumentService
from apps.projects.services.access import ProjectAccessService
from apps.projects.services.authorization import ProjectAuthorizationService
from .models import OprReserve, OprReservePhoto
from .annotation_service import AnnotationConflict, save_annotations


class MultipleImages(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    def clean(self, data, initial=None):
        if not isinstance(data, (list, tuple)):
            data = [data] if data else []
        if not data:
            raise forms.ValidationError("Sélectionnez au moins une photo.")
        return [super(MultipleImageField, self).clean(item, initial) for item in data]


class PhotoImportForm(forms.Form):
    folder = forms.ModelChoiceField(queryset=DocumentFolder.objects.none(), label="Dossier documentaire")
    files = MultipleImageField(widget=MultipleImages(attrs={"accept": "image/jpeg,image/png,image/webp", "multiple": True}), label="Photos")

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["folder"].queryset = DocumentFolder.objects.filter(project=project, is_active=True).order_by("name")

    def clean_files(self):
        files = self.files.getlist("files")
        if not files or len(files) > 10:
            raise forms.ValidationError("Sélectionnez entre 1 et 10 photos.")
        expected = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
        validator = forms.ImageField()
        for item in files:
            if item.size > 20 * 1024 * 1024:
                raise forms.ValidationError("Chaque photo doit faire au maximum 20 Mo.")
            image = validator.clean(item)
            if expected.get(Path(item.name).suffix.lower()) != image.image.format:
                raise forms.ValidationError("Utilisez une image JPEG, PNG ou WebP dont l'extension correspond au contenu.")
            item.seek(0)
        return files


class PhotoBase(LoginRequiredMixin, View):
    def get_reserve(self):
        reserve = get_object_or_404(OprReserve.objects.select_related("opr__project").filter(opr__project__in=ProjectAccessService.get_accessible_projects(self.request.user)), pk=self.kwargs["pk"])
        return reserve

    def check_write(self, reserve):
        if not ProjectAuthorizationService.can_work_on_project(user=self.request.user, project=reserve.opr.project):
            raise PermissionDenied

    def return_url(self, reserve):
        candidate = self.request.POST.get("next") or self.request.GET.get("next", "")
        if candidate and url_has_allowed_host_and_scheme(candidate, allowed_hosts={self.request.get_host()}, require_https=self.request.is_secure()):
            return candidate
        return reverse("opr:reserve-update", kwargs={"pk": reserve.pk})


class ReservePhotoListView(PhotoBase):
    def get(self, request, pk):
        reserve = self.get_reserve()
        project = reserve.opr.project
        photos = reserve.photos.select_related("version", "version__document", "annotated_document", "annotated_document__current_version").filter(version__document__trashed_at__isnull=True)
        available = DocumentVersion.objects.filter(document__project=project, document__trashed_at__isnull=True, document__current_version_id=models.F("pk"), technical_type=DocumentVersion.TechnicalType.IMAGE).select_related("document", "document__folder").exclude(opr_reserve_photos__reserve=reserve).order_by("document__title")
        return render(request, "opr/reserve_photos.html", {"page_title": f"Photos : {reserve.reference} — {reserve.title}", "page_subtitle": "La suppression d'une association ne supprime pas le document de la GED.", "page_back_label": "Retour à la réserve", "page_back_url": self.return_url(reserve), "reserve": reserve, "photos": photos, "available": available, "form": PhotoImportForm(project=project), "can_edit": ProjectAuthorizationService.can_work_on_project(user=request.user, project=project), "return_url": self.return_url(reserve)})


class ReservePhotoAddView(PhotoBase):
    def post(self, request, pk):
        reserve = self.get_reserve()
        self.check_write(reserve)
        version = get_object_or_404(DocumentVersion.objects.filter(document__project=reserve.opr.project, document__trashed_at__isnull=True, document__current_version_id=models.F("pk"), technical_type=DocumentVersion.TechnicalType.IMAGE), pk=request.POST.get("version"))
        OprReservePhoto.objects.get_or_create(reserve=reserve, version=version, defaults={"added_by": request.user})
        messages.success(request, "Photo associée à la réserve.")
        return redirect(self.return_url(reserve))


class ReservePhotoImportView(PhotoBase):
    def post(self, request, pk):
        reserve = self.get_reserve()
        self.check_write(reserve)
        form = PhotoImportForm(request.POST, request.FILES, project=reserve.opr.project)
        if not form.is_valid():
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)
            return redirect(self.return_url(reserve))
        lifecycle = get_object_or_404(CatalogValue, catalog_type__code="DOCUMENT_LIFECYCLE", catalog_type__is_active=True, code="ACTIVE", is_active=True)
        types = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
        for image in form.cleaned_data["files"]:
            document = DocumentService().import_document(project=reserve.opr.project, folder=form.cleaned_data["folder"], title=Path(image.name).stem, document_type=None, status=None, lifecycle=lifecycle, content=image, original_filename=image.name, mime_type=types[Path(image.name).suffix.lower()], user=request.user)
            document.refresh_from_db(fields=["current_version"])
            OprReservePhoto.objects.create(reserve=reserve, version=document.current_version, added_by=request.user)
        messages.success(request, "Photos importées et associées à la réserve.")
        return redirect(self.return_url(reserve))


class ReservePhotoRemoveView(PhotoBase):
    def post(self, request, pk, photo_pk):
        reserve = self.get_reserve()
        self.check_write(reserve)
        photo = get_object_or_404(OprReservePhoto, pk=photo_pk, reserve=reserve)
        photo.delete()
        messages.success(request, "Association retirée. La photo reste dans la documentation.")
        return redirect(self.return_url(reserve))


class ReservePhotoAnnotateView(PhotoBase):
    def get(self, request, pk, photo_pk):
        reserve = self.get_reserve()
        self.check_write(reserve)
        photo = get_object_or_404(
            OprReservePhoto.objects.select_related("version", "version__document"),
            pk=photo_pk, reserve=reserve,
            version__document__project=reserve.opr.project,
            version__document__trashed_at__isnull=True,
            version__technical_type=DocumentVersion.TechnicalType.IMAGE,
        )
        return render(request, "opr/reserve_photo_annotate.html", {"page_title": f"Annoter : {photo.version.document.title}", "page_back_label": "Retour aux photos", "page_back_url": reverse("opr:reserve-photos", args=[reserve.pk]), "reserve": reserve, "photo": photo})

    def post(self, request, pk, photo_pk):
        reserve = self.get_reserve()
        self.check_write(reserve)
        photo = get_object_or_404(OprReservePhoto.objects.select_related("version__document"), pk=photo_pk, reserve=reserve, version__document__project=reserve.opr.project, version__document__trashed_at__isnull=True, version__technical_type=DocumentVersion.TechnicalType.IMAGE)
        try:
            revision = int(request.POST.get("revision", ""))
            if revision < 0:
                raise ValueError
            revision = save_annotations(photo_id=photo.pk, project=reserve.opr.project, user=request.user, revision=revision, annotations=request.POST.get("annotations"), image=request.FILES.get("image"))
        except ValueError:
            return JsonResponse({"error": "Révision invalide."}, status=400)
        except ValidationError as exc:
            return JsonResponse({"error": "; ".join(exc.messages)}, status=400)
        except AnnotationConflict:
            return JsonResponse({"error": "Cette photo a été modifiée ailleurs. Copiez votre travail avant de recharger la page."}, status=409)
        except CatalogValue.DoesNotExist:
            return JsonResponse({"error": "Le statut documentaire ACTIF n'est pas configuré."}, status=400)
        return JsonResponse({"ok": True, "revision": revision})
