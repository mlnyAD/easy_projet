

from __future__ import annotations

from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from django.http import HttpResponseBadRequest
from django.shortcuts import (
    get_object_or_404,
    redirect,
)
from django.urls import reverse
from django.views import View
from django.views.generic import FormView, ListView, TemplateView

from apps.core.models import ClientEnvironment

from framework.integrations.django.list_view import EPListViewMixin

from .lists import (
    CLIENT_ENVIRONMENT_LIST_DEFINITION,
    DOCUMENT_FOLDER_TEMPLATE_LIST_DEFINITION,
    DOE_TEMPLATE_LIST_DEFINITION,
)
from .forms import (
    DocumentFolderTemplateFolderForm,
    DocumentFolderTemplateForm,
    DoeTemplateFolderForm,
    DoeTemplateForm,
)
from .models import (
    DocumentFolderTemplate,
    DocumentFolderTemplateFolder,
    DoeTemplate,
    DoeTemplateFolder,
)
from .services.access import (
    ClientConfigurationAccessService,
)
from apps.documents.models import DocumentEditLock
from apps.documents.services import DocumentEditLockService


class ClientConfigurationHomeView(
    LoginRequiredMixin,
    EPListViewMixin,
    ListView,
):
    """
    Liste des environnements clients administrables par
    l'utilisateur connecté.
    """

    model = ClientEnvironment
    template_name = "client_configuration/home.html"
    context_object_name = "client_environments"
    list_definition = CLIENT_ENVIRONMENT_LIST_DEFINITION
    row_actions_template = (
        "client_configuration/client_environment_actions.html"
    )

    def get_queryset(self):
        return (
            ClientConfigurationAccessService
            .get_manageable_client_environments(
                self.request.user
            )
            .annotate(
                folder_template_count=Count(
                    "document_folder_templates",
                    distinct=True,
                ),
                doe_template_count=Count(
                    "doe_templates",
                    distinct=True,
                ),
            )
        )

    def get_sort_field_map(self) -> dict[str, str]:
        return {
            "company_display": "company__name",
            "siret_display": "company__siret",
            "city_display": "company__city",
            "folder_template_count": "folder_template_count",
            "doe_template_count": "doe_template_count",
        }

    def paginate_queryset(self, queryset, page_size):
        paginator, page, object_list, is_paginated = (
            super().paginate_queryset(queryset, page_size)
        )

        rows = list(object_list)

        for environment in rows:
            company = environment.company

            environment.company_display = company.name
            environment.siret_display = company.siret_display or ""
            environment.city_display = company.city or ""

        page.object_list = rows

        return paginator, page, rows, is_paginated

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "page_title": "Configuration client",
                "page_subtitle": (
                    "Paramétrages communs aux projets d'un "
                    "environnement client."
                ),
                "list_empty_message": (
                    "Vous n'administrez aucun environnement client."
                ),
            }
        )

        return context


class ClientEnvironmentConfigurationMixin(
    LoginRequiredMixin,
):
    """
    Charge un environnement client uniquement lorsqu'il est
    administrable par l'utilisateur connecté.
    """

    client_environment_url_kwarg = (
        "client_environment_pk"
    )

    def get_client_environment(self) -> ClientEnvironment:
        if not hasattr(
            self,
            "_client_environment",
        ):
            self._client_environment = get_object_or_404(
                ClientConfigurationAccessService
                .get_manageable_client_environments(
                    self.request.user
                ),
                pk=self.kwargs[
                    self.client_environment_url_kwarg
                ],
            )

        return self._client_environment
    


class ClientEnvironmentMaintenanceMixin(
    ClientEnvironmentConfigurationMixin,
):
    """
    Fournit le périmètre documentaire sur lequel l'utilisateur
    peut exécuter des commandes de maintenance.
    """

    def get_maintainable_projects(self):
        if not hasattr(
            self,
            "_maintainable_projects",
        ):
            self._maintainable_projects = (
                ClientConfigurationAccessService
                .get_maintainable_projects(
                    self.request.user,
                    client_environment=(
                        self.get_client_environment()
                    ),
                )
            )

        return self._maintainable_projects

    def get_maintainable_edit_locks(self):
        return (
            DocumentEditLock.objects
            .filter(
                document__project__in=(
                    self.get_maintainable_projects()
                ),
            )
            .select_related(
                "document",
                "document__project",
                "user",
                "version",
            )
        )


class ClientEnvironmentCommandsView(
    ClientEnvironmentMaintenanceMixin,
    TemplateView,
):
    """
    Affiche les commandes de maintenance accessibles dans
    l'environnement client courant.
    """

    template_name = (
        "client_configuration/"
        "client_environment_commands.html"
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        client_environment = (
            self.get_client_environment()
        )
        now = timezone.now()

        edit_locks = list(
            self.get_maintainable_edit_locks()
            .order_by(
                "expires_at",
                "document__project__reference",
                "document__title",
            )
        )

        expired_lock_count = 0

        for edit_lock in edit_locks:
            edit_lock.is_expired = (
                edit_lock.expires_at <= now
            )

            if edit_lock.is_expired:
                expired_lock_count += 1

        context.update(
            {
                "client_environment": client_environment,
                "edit_locks": edit_locks,
                "expired_lock_count": expired_lock_count,
            }
        )

        return context


class DocumentEditLockExpiredCleanupView(
    ClientEnvironmentMaintenanceMixin,
    View,
):
    """
    Supprime les verrous expirés dans le périmètre autorisé.
    """

    def post(self, request, *args, **kwargs):
        deleted_count = (
            DocumentEditLockService.release_expired(
                locks=self.get_maintainable_edit_locks(),
                user=request.user,
            )
        )

        if deleted_count:
            messages.success(
                request,
                (
                    f"{deleted_count} verrou(s) expiré(s) "
                    "ont été supprimés."
                ),
            )
        else:
            messages.info(
                request,
                "Aucun verrou expiré à supprimer.",
            )

        return redirect(
            "client_configuration:client-environment",
            client_environment_pk=(
                self.get_client_environment().pk
            ),
        )


class DocumentEditLockForceReleaseView(
    ClientEnvironmentMaintenanceMixin,
    View,
):
    """
    Libère un verrou sélectionné dans le périmètre autorisé.
    """

    lock_url_kwarg = "lock_pk"

    def post(self, request, *args, **kwargs):
        edit_lock = get_object_or_404(
            self.get_maintainable_edit_locks(),
            pk=self.kwargs[
                self.lock_url_kwarg
            ],
        )

        released = (
            DocumentEditLockService.force_release(
                lock=edit_lock,
                user=request.user,
            )
        )

        if released:
            messages.success(
                request,
                (
                    "Le verrou d'édition a été "
                    "libéré."
                ),
            )
        else:
            messages.info(
                request,
                (
                    "Le verrou avait déjà été supprimé "
                    "ou remplacé."
                ),
            )

        return redirect(
            "client_configuration:client-environment",
            client_environment_pk=(
                self.get_client_environment().pk
            ),
        )
        

class ConfigurationTemplateListView(
    ClientEnvironmentConfigurationMixin,
    EPListViewMixin,
    ListView,
):
    """
    Liste standard des modèles configurables d'un environnement
    client (arborescences documentaires, modèles de DOE...).
    """

    template_name = "client_configuration/template_list.html"
    context_object_name = "templates"

    page_title: str = ""
    page_subtitle: str = ""
    create_url_name: str = ""

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .filter(
                client_environment=self.get_client_environment(),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        client_environment = self.get_client_environment()

        context.update(
            {
                "client_environment": client_environment,
                "page_title": self.page_title,
                "page_subtitle": (
                    f"{client_environment.company.name}"
                    f" · {self.page_subtitle}"
                ),
                "page_back_url": reverse(
                    "client_configuration:home"
                ),
                "page_back_label": "Configuration client",
                "page_action_label": "Nouveau modèle",
                "page_action_icon": "plus",
                "page_action_url": reverse(
                    self.create_url_name,
                    kwargs={
                        "client_environment_pk": (
                            client_environment.pk
                        ),
                    },
                ),
            }
        )

        return context


class DocumentFolderTemplateListView(
    ConfigurationTemplateListView,
):
    """
    Liste les modèles documentaires d'un environnement client.
    """

    model = DocumentFolderTemplate
    list_definition = DOCUMENT_FOLDER_TEMPLATE_LIST_DEFINITION
    row_actions_template = (
        "client_configuration/"
        "document_folder_template_actions.html"
    )
    page_title = "Arborescences documentaires"
    page_subtitle = (
        "modèles de dossiers appliqués aux nouveaux projets"
    )
    create_url_name = (
        "client_configuration:document-folder-template-create"
    )


class DocumentFolderTemplateMixin(
    ClientEnvironmentConfigurationMixin,
):
    """
    Charge un modèle documentaire appartenant à l'environnement
    client administrable courant.
    """

    template_url_kwarg = "template_pk"

    def get_document_folder_template(
        self,
    ) -> DocumentFolderTemplate:
        if not hasattr(
            self,
            "_document_folder_template",
        ):
            self._document_folder_template = (
                get_object_or_404(
                    DocumentFolderTemplate.objects
                    .filter(
                        client_environment=(
                            self.get_client_environment()
                        ),
                    ),
                    pk=self.kwargs[
                        self.template_url_kwarg
                    ],
                )
            )

        return self._document_folder_template


class DocumentFolderTemplateCreateView(
    ClientEnvironmentConfigurationMixin,
    FormView,
):
    """
    Crée un modèle d'arborescence documentaire.
    """

    template_name = (
        "client_configuration/"
        "document_folder_template_form.html"
    )
    form_class = DocumentFolderTemplateForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        kwargs["client_environment"] = (
            self.get_client_environment()
        )

        return kwargs

    def form_valid(self, form):
        template = form.save()

        messages.success(
            self.request,
            (
                "Le modèle d'arborescence documentaire "
                "a été créé."
            ),
        )

        return redirect(
            "client_configuration:"
            "document-folder-template-folders",
            client_environment_pk=(
                template.client_environment_id
            ),
            template_pk=template.pk,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "client_environment": (
                    self.get_client_environment()
                ),
                "page_title": (
                    "Nouveau modèle d'arborescence"
                ),
                "submit_label": "Créer le modèle",
            }
        )

        return context


class DocumentFolderTemplateUpdateView(
    DocumentFolderTemplateMixin,
    FormView,
):
    """
    Modifie les informations générales d'un modèle
    d'arborescence documentaire.
    """

    template_name = (
        "client_configuration/"
        "document_folder_template_form.html"
    )
    form_class = DocumentFolderTemplateForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        kwargs.update(
            {
                "instance": (
                    self.get_document_folder_template()
                ),
                "client_environment": (
                    self.get_client_environment()
                ),
            }
        )

        return kwargs

    def form_valid(self, form):
        template = form.save()

        messages.success(
            self.request,
            (
                "Le modèle d'arborescence documentaire "
                "a été modifié."
            ),
        )

        return redirect(
            "client_configuration:"
            "document-folder-template-folders",
            client_environment_pk=(
                template.client_environment_id
            ),
            template_pk=template.pk,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "client_environment": (
                    self.get_client_environment()
                ),
                "document_folder_template": (
                    self.get_document_folder_template()
                ),
                "page_title": (
                    "Modifier le modèle d'arborescence"
                ),
                "submit_label": "Enregistrer",
            }
        )

        return context


class DocumentFolderTemplateFolderListView(
    DocumentFolderTemplateMixin,
    TemplateView,
):
    """
    Affiche l'arborescence et permet d'ajouter ou modifier
    un dossier depuis le même volet latéral.
    """

    template_name = "client_configuration/template_folders.html"

    folder_tree = {
        "list_label": "Arborescences documentaires",
        "subtitle": (
            "Dossiers créés automatiquement dans les nouveaux projets."
        ),
        "list_url": "client_configuration:document-folder-template-list",
        "update_url": "client_configuration:document-folder-template-update",
        "folders_url": "client_configuration:document-folder-template-folders",
        "delete_url": (
            "client_configuration:document-folder-template-folder-delete"
        ),
    }

    def get_context_data(self, **kwargs):
        folder_form = kwargs.pop(
            "folder_form",
            None,
        )
        selected_folder = kwargs.pop(
            "selected_folder",
            None,
        )

        context = super().get_context_data(**kwargs)

        template = self.get_document_folder_template()

        if selected_folder is None:
            selected_folder = self._get_selected_folder(
                folder_pk=self.request.GET.get(
                    "folder",
                    "",
                ),
            )

        if folder_form is None:
            folder_form = DocumentFolderTemplateFolderForm(
                instance=selected_folder,
                template=template,
                initial=self._get_initial_parent(),
            )

        folders = list(
            DocumentFolderTemplateFolder.objects
            .filter(
                template=template,
            )
            .order_by(
                "parent_id",
                "sort_order",
                "name",
            )
        )

        context.update(
            {
                "client_environment": (
                    self.get_client_environment()
                ),
                "document_folder_template": template,
                "folder_template": template,
                "folder_tree": self.folder_tree,
                "folder_rows": self._build_folder_rows(
                    folders=folders,
                ),
                "folder_form": folder_form,
                "selected_folder": selected_folder,
                "parent_options": (
                    self._build_parent_options(
                        form=folder_form,
                    )
                ),
            }
        )

        return context

    def post(self, request, *args, **kwargs):
        template = self.get_document_folder_template()

        selected_folder = self._get_selected_folder(
            folder_pk=request.POST.get(
                "folder_pk",
                "",
            ),
        )

        folder_form = DocumentFolderTemplateFolderForm(
            request.POST,
            instance=selected_folder,
            template=template,
        )

        if folder_form.is_valid():
            folder_form.save()

            messages.success(
                request,
                (
                    "Le dossier a été modifié."
                    if selected_folder is not None
                    else "Le dossier a été ajouté."
                ),
            )

            return redirect(
                "client_configuration:"
                "document-folder-template-folders",
                client_environment_pk=(
                    template.client_environment_id
                ),
                template_pk=template.pk,
            )

        return self.render_to_response(
            self.get_context_data(
                folder_form=folder_form,
                selected_folder=selected_folder,
            )
        )

    def _get_initial_parent(self) -> dict:
        """
        Valeur initiale du parent lorsque l'on ajoute un sous-dossier
        depuis l'icône d'une ligne (paramètre ?parent=).
        """

        parent_pk = (self.request.GET.get("parent") or "").strip()

        return {"parent": parent_pk} if parent_pk else {}

    def _get_selected_folder(
        self,
        *,
        folder_pk: str,
    ) -> DocumentFolderTemplateFolder | None:
        folder_pk = (folder_pk or "").strip()

        if not folder_pk:
            return None

        return get_object_or_404(
            DocumentFolderTemplateFolder.objects
            .filter(
                template=(
                    self.get_document_folder_template()
                ),
            ),
            pk=folder_pk,
        )

    @staticmethod
    def _build_parent_options(
        *,
        form: DocumentFolderTemplateFolderForm,
    ) -> tuple[dict, ...]:
        """
        Prépare les options du sélecteur parent, avec l'option
        effectivement sélectionnée par le formulaire.
        """

        selected_value = str(
            form["parent"].value() or ""
        )

        return tuple(
            {
                "value": str(value or ""),
                "label": label,
                "selected": (
                    str(value or "")
                    == selected_value
                ),
            }
            for value, label in (
                form.fields["parent"].choices
            )
        )

    @staticmethod
    def _build_folder_rows(
        *,
        folders: list[DocumentFolderTemplateFolder],
    ) -> list[dict]:
        """
        Transforme les dossiers en liste affichable sous la forme
        d'une arborescence textuelle.
        """

        folders_by_parent = defaultdict(list)

        for folder in folders:
            folders_by_parent[
                folder.parent_id
            ].append(folder)

        rows = []

        def append_children(
            *,
            parent_id,
            prefix: str,
        ) -> None:
            children = folders_by_parent[parent_id]

            for index, folder in enumerate(children):
                is_last = index == len(children) - 1

                if parent_id is None:
                    tree_prefix = ""
                    child_prefix = ""
                else:
                    tree_prefix = (
                        prefix
                        + (
                            "└── "
                            if is_last
                            else "├── "
                        )
                    )
                    child_prefix = (
                        prefix
                        + (
                            "    "
                            if is_last
                            else "│   "
                        )
                    )

                rows.append(
                    {
                        "folder": folder,
                        "tree_prefix": tree_prefix,
                        "depth": len(tree_prefix) // 4,
                    }
                )

                append_children(
                    parent_id=folder.pk,
                    prefix=child_prefix,
                )

        append_children(
            parent_id=None,
            prefix="",
        )

        return rows
    
    
class DocumentFolderTemplateFolderFormMixin(
    DocumentFolderTemplateMixin,
):
    """
    Fonctions communes aux formulaires de dossiers
    d'un modèle d'arborescence.
    """

    form_class = DocumentFolderTemplateFolderForm
    template_name = (
        "client_configuration/"
        "document_folder_template_folder_form.html"
    )

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        kwargs["template"] = (
            self.get_document_folder_template()
        )

        return kwargs

    def get_success_url(self) -> str:
        template = self.get_document_folder_template()

        return reverse(
            "client_configuration:"
            "document-folder-template-folders",
            kwargs={
                "client_environment_pk": (
                    template.client_environment_id
                ),
                "template_pk": template.pk,
            },
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "client_environment": (
                    self.get_client_environment()
                ),
                "document_folder_template": (
                    self.get_document_folder_template()
                ),
            }
        )

        return context


class DocumentFolderTemplateFolderCreateView(
    DocumentFolderTemplateFolderFormMixin,
    FormView,
):
    """
    Crée un dossier dans un modèle d'arborescence.
    """

    def form_valid(self, form):
        form.save()

        messages.success(
            self.request,
            "Le dossier a été ajouté au modèle.",
        )

        return redirect(
            self.get_success_url()
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "page_title": "Ajouter un dossier",
                "submit_label": "Ajouter le dossier",
            }
        )

        return context


class DocumentFolderTemplateFolderUpdateView(
    DocumentFolderTemplateFolderFormMixin,
    FormView,
):
    """
    Modifie un dossier d'un modèle d'arborescence.
    """

    folder_url_kwarg = "folder_pk"

    def get_folder(self) -> DocumentFolderTemplateFolder:
        if not hasattr(
            self,
            "_folder",
        ):
            self._folder = get_object_or_404(
                DocumentFolderTemplateFolder.objects
                .filter(
                    template=(
                        self.get_document_folder_template()
                    ),
                ),
                pk=self.kwargs[
                    self.folder_url_kwarg
                ],
            )

        return self._folder

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        kwargs["instance"] = self.get_folder()

        return kwargs

    def form_valid(self, form):
        form.save()

        messages.success(
            self.request,
            "Le dossier a été modifié.",
        )

        return redirect(
            self.get_success_url()
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "folder": self.get_folder(),
                "page_title": "Modifier le dossier",
                "submit_label": "Enregistrer",
            }
        )

        return context


class DocumentFolderTemplateFolderDeleteView(
    DocumentFolderTemplateMixin,
    View,
):
    """
    Supprime un dossier vide d'un modèle d'arborescence.
    """

    folder_url_kwarg = "folder_pk"

    def post(self, request, *args, **kwargs):
        template = self.get_document_folder_template()

        folder = get_object_or_404(
            DocumentFolderTemplateFolder.objects
            .filter(
                template=template,
            ),
            pk=self.kwargs[
                self.folder_url_kwarg
            ],
        )

        if folder.children.exists():
            messages.error(
                request,
                (
                    "Le dossier contient des sous-dossiers. "
                    "Supprimez-les ou déplacez-les auparavant."
                ),
            )
        else:
            folder.delete()

            messages.success(
                request,
                "Le dossier a été supprimé.",
            )

        return redirect(
            "client_configuration:"
            "document-folder-template-folders",
            client_environment_pk=(
                template.client_environment_id
            ),
            template_pk=template.pk,
        )
        
        
class DoeTemplateListView(ConfigurationTemplateListView):
    """
    Liste les modèles de DOE d'un environnement client.
    """

    model = DoeTemplate
    list_definition = DOE_TEMPLATE_LIST_DEFINITION
    row_actions_template = (
        "client_configuration/doe_template_actions.html"
    )
    page_title = "Modèles de DOE"
    page_subtitle = (
        "structures proposées lors de la génération du DOE"
    )
    create_url_name = (
        "client_configuration:doe-template-create"
    )


class DoeTemplateMixin(
    ClientEnvironmentConfigurationMixin,
):
    """
    Charge un modèle de DOE appartenant à l'environnement
    client administrable courant.
    """

    template_url_kwarg = "template_pk"

    def get_doe_template(self) -> DoeTemplate:
        if not hasattr(
            self,
            "_doe_template",
        ):
            self._doe_template = get_object_or_404(
                DoeTemplate.objects.filter(
                    client_environment=(
                        self.get_client_environment()
                    ),
                ),
                pk=self.kwargs[
                    self.template_url_kwarg
                ],
            )

        return self._doe_template


class DoeTemplateCreateView(
    ClientEnvironmentConfigurationMixin,
    FormView,
):
    """
    Crée un modèle de DOE.
    """

    template_name = (
        "client_configuration/"
        "doe_template_form.html"
    )
    form_class = DoeTemplateForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        kwargs["client_environment"] = (
            self.get_client_environment()
        )

        return kwargs

    def form_valid(self, form):
        template = form.save()

        messages.success(
            self.request,
            "Le modèle de DOE a été créé.",
        )

        return redirect(
            "client_configuration:doe-template-folders",
            client_environment_pk=(
                template.client_environment_id
            ),
            template_pk=template.pk,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "client_environment": (
                    self.get_client_environment()
                ),
                "page_title": "Nouveau modèle de DOE",
                "submit_label": "Créer le modèle",
            }
        )

        return context


class DoeTemplateUpdateView(
    DoeTemplateMixin,
    FormView,
):
    """
    Modifie les informations générales d'un modèle de DOE.
    """

    template_name = (
        "client_configuration/"
        "doe_template_form.html"
    )
    form_class = DoeTemplateForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        kwargs.update(
            {
                "instance": self.get_doe_template(),
                "client_environment": (
                    self.get_client_environment()
                ),
            }
        )

        return kwargs

    def form_valid(self, form):
        template = form.save()

        messages.success(
            self.request,
            "Le modèle de DOE a été modifié.",
        )

        return redirect(
            "client_configuration:doe-template-folders",
            client_environment_pk=(
                template.client_environment_id
            ),
            template_pk=template.pk,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(
            {
                "client_environment": (
                    self.get_client_environment()
                ),
                "doe_template": self.get_doe_template(),
                "page_title": "Modifier le modèle de DOE",
                "submit_label": "Enregistrer",
            }
        )

        return context


class DoeTemplateFolderListView(
    DoeTemplateMixin,
    TemplateView,
):
    """
    Affiche l'arborescence d'un modèle de DOE et permet
    d'ajouter ou modifier un dossier dans le volet latéral.
    """

    template_name = "client_configuration/template_folders.html"

    folder_tree = {
        "list_label": "Modèles de DOE",
        "subtitle": (
            "Structure qui sera proposée lors de la génération du DOE."
        ),
        "list_url": "client_configuration:doe-template-list",
        "update_url": "client_configuration:doe-template-update",
        "folders_url": "client_configuration:doe-template-folders",
        "delete_url": "client_configuration:doe-template-folder-delete",
    }

    def get_context_data(self, **kwargs):
        folder_form = kwargs.pop(
            "folder_form",
            None,
        )
        selected_folder = kwargs.pop(
            "selected_folder",
            None,
        )

        context = super().get_context_data(**kwargs)

        template = self.get_doe_template()

        if selected_folder is None:
            selected_folder = self._get_selected_folder(
                folder_pk=self.request.GET.get(
                    "folder",
                    "",
                ),
            )

        if folder_form is None:
            folder_form = DoeTemplateFolderForm(
                instance=selected_folder,
                template=template,
                initial=self._get_initial_parent(),
            )

        folders = list(
            DoeTemplateFolder.objects
            .filter(template=template)
            .order_by(
                "parent_id",
                "sort_order",
                "name",
            )
        )

        context.update(
            {
                "client_environment": (
                    self.get_client_environment()
                ),
                "doe_template": template,
                "folder_template": template,
                "folder_tree": self.folder_tree,
                "folder_rows": self._build_folder_rows(
                    folders=folders,
                ),
                "folder_form": folder_form,
                "selected_folder": selected_folder,
                "parent_options": (
                    self._build_parent_options(
                        form=folder_form,
                    )
                ),
            }
        )

        return context

    def post(self, request, *args, **kwargs):
        template = self.get_doe_template()

        selected_folder = self._get_selected_folder(
            folder_pk=request.POST.get(
                "folder_pk",
                "",
            ),
        )

        folder_form = DoeTemplateFolderForm(
            request.POST,
            instance=selected_folder,
            template=template,
        )

        if folder_form.is_valid():
            folder_form.save()

            messages.success(
                request,
                (
                    "Le dossier a été modifié."
                    if selected_folder is not None
                    else "Le dossier a été ajouté."
                ),
            )

            return redirect(
                "client_configuration:doe-template-folders",
                client_environment_pk=(
                    template.client_environment_id
                ),
                template_pk=template.pk,
            )

        return self.render_to_response(
            self.get_context_data(
                folder_form=folder_form,
                selected_folder=selected_folder,
            )
        )

    def _get_initial_parent(self) -> dict:
        """
        Valeur initiale du parent lorsque l'on ajoute un sous-dossier
        depuis l'icône d'une ligne (paramètre ?parent=).
        """

        parent_pk = (self.request.GET.get("parent") or "").strip()

        return {"parent": parent_pk} if parent_pk else {}

    def _get_selected_folder(
        self,
        *,
        folder_pk: str,
    ) -> DoeTemplateFolder | None:
        folder_pk = (folder_pk or "").strip()

        if not folder_pk:
            return None

        return get_object_or_404(
            DoeTemplateFolder.objects
            .filter(
                template=self.get_doe_template(),
            ),
            pk=folder_pk,
        )

    @staticmethod
    def _build_parent_options(
        *,
        form: DoeTemplateFolderForm,
    ) -> tuple[dict, ...]:
        selected_value = str(
            form["parent"].value() or ""
        )

        return tuple(
            {
                "value": str(value or ""),
                "label": label,
                "selected": (
                    str(value or "")
                    == selected_value
                ),
            }
            for value, label in (
                form.fields["parent"].choices
            )
        )

    @staticmethod
    def _build_folder_rows(
        *,
        folders: list[DoeTemplateFolder],
    ) -> list[dict]:
        folders_by_parent = defaultdict(list)

        for folder in folders:
            folders_by_parent[
                folder.parent_id
            ].append(folder)

        rows = []

        def append_children(
            *,
            parent_id,
            prefix: str,
        ) -> None:
            children = folders_by_parent[parent_id]

            for index, folder in enumerate(children):
                is_last = index == len(children) - 1

                if parent_id is None:
                    tree_prefix = ""
                    child_prefix = ""
                else:
                    tree_prefix = (
                        prefix
                        + (
                            "└── "
                            if is_last
                            else "├── "
                        )
                    )
                    child_prefix = (
                        prefix
                        + (
                            "    "
                            if is_last
                            else "│   "
                        )
                    )

                rows.append(
                    {
                        "folder": folder,
                        "tree_prefix": tree_prefix,
                        "depth": len(tree_prefix) // 4,
                    }
                )

                append_children(
                    parent_id=folder.pk,
                    prefix=child_prefix,
                )

        append_children(
            parent_id=None,
            prefix="",
        )

        return rows


class DoeTemplateFolderDeleteView(
    DoeTemplateMixin,
    View,
):
    """
    Supprime un dossier vide d'un modèle de DOE.
    """

    folder_url_kwarg = "folder_pk"

    def post(self, request, *args, **kwargs):
        template = self.get_doe_template()

        folder = get_object_or_404(
            DoeTemplateFolder.objects
            .filter(template=template),
            pk=self.kwargs[
                self.folder_url_kwarg
            ],
        )

        if folder.children.exists():
            messages.error(
                request,
                (
                    "Le dossier contient des sous-dossiers. "
                    "Supprimez-les ou déplacez-les auparavant."
                ),
            )
        else:
            folder.delete()

            messages.success(
                request,
                "Le dossier a été supprimé.",
            )

        return redirect(
            "client_configuration:doe-template-folders",
            client_environment_pk=(
                template.client_environment_id
            ),
            template_pk=template.pk,
        )