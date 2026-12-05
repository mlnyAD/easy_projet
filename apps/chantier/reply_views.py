import re

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import Http404
from django.shortcuts import redirect, render
from django.views import View

from apps.chantier.forms import ChantierMessageForm
from apps.communications.models import CommunicationMessageRecipient
from apps.communications.recipient_scope import CommunicationRecipientScope
from apps.communications.reply_service import CommunicationReplyService
from apps.users.models import User


class ChantierReplyForm(ChantierMessageForm):
    recipients = forms.ModelMultipleChoiceField(queryset=User.objects.none(), required=False, widget=forms.CheckboxSelectMultiple)
    external_to = forms.CharField(label="Adresses externes À", required=False, max_length=2540, widget=forms.Textarea(attrs={"rows": 2}))
    external_cc = forms.CharField(label="Adresses externes CC", required=False, max_length=2540, widget=forms.Textarea(attrs={"rows": 2}))
    confirm_external_files = forms.BooleanField(label="Je confirme l’envoi des pièces jointes à l’extérieur.", required=False)

    def __init__(self, *args, recipients, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["recipients"].queryset = recipients

    def clean(self):
        cleaned = super().clean()
        addresses = {}
        for field, purpose in (("external_to", "ACTION"), ("external_cc", "INFORMATION")):
            for value in re.split(r"[,;\n]+", cleaned.get(field, "")):
                email = value.strip().lower()
                if not email:
                    continue
                try:
                    validate_email(email)
                except ValidationError:
                    self.add_error(field, "Adresse e-mail invalide : " + email)
                    continue
                if email in addresses and addresses[email] != purpose:
                    self.add_error(field, "Une adresse ne peut pas être à la fois en À et en CC.")
                addresses[email] = purpose
        if len(addresses) > 10:
            raise ValidationError("Dix adresses e-mail maximum sont autorisées.")
        if not cleaned.get("recipients") and not addresses and "recipients" not in self.errors:
            raise ValidationError("Choisissez au moins un destinataire.")
        cleaned["external_addresses"] = addresses
        return cleaned


class ChantierMessageReplyView(LoginRequiredMixin, View):
    template_name = "chantier/message_reply.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        try:
            self.original = CommunicationReplyService.visible_message(user=request.user, message_id=kwargs["message_pk"])
        except ValidationError:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def context(self, request, data=None):
        environments = CommunicationRecipientScope.environments(user=request.user)
        environment_id = (data.get("environment") if data is not None else request.GET.get("environment")) or None
        projects = list(self.original.conversation.projects.all()[:2])
        scope_error = None
        try:
            if len(projects) > 1:
                raise ValidationError("Cette ancienne conversation concerne plusieurs projets ; créez un nouveau message.")
            project = projects[0] if projects else None
            recipients = CommunicationRecipientScope.recipients(user=request.user, project=project, environment_id=environment_id)
            original_recipients = CommunicationReplyService.original_internal_recipients(user=request.user, message_id=self.original.pk, environment_id=environment_id)
        except ValidationError as error:
            scope_error = error.messages[0]
            recipients = User.objects.none()
            original_recipients = []
        initial = {}
        if data is None and not scope_error:
            available = {item["user"].pk for item in original_recipients if item["available"]}
            if request.GET.get("mode") == "all":
                initial["recipients"] = list(available)
                distributions = self.original.recipients.filter(channel=CommunicationMessageRecipient.Channel.EMAIL)
                for purpose, field in (("ACTION", "external_to"), ("INFORMATION", "external_cc")):
                    initial[field] = "\n".join(d.destination_email for d in distributions if d.purpose == purpose and d.destination_email)
            elif self.original.author_id in available:
                initial["recipients"] = [self.original.author_id]
            elif self.original.sender_email:
                initial["external_to"] = self.original.sender_email
        form = ChantierReplyForm(data=data, recipients=recipients, initial=initial)
        selected = {str(value) for value in (form["recipients"].value() or [])}
        original_purposes = {str(d.user_id): d.purpose for d in self.original.recipients.filter(
            channel=CommunicationMessageRecipient.Channel.INTERNAL, user__isnull=False,
        )}
        rows = [{"user": recipient, "checked": str(recipient.pk) in selected,
                 "purpose": data.get("purpose_" + str(recipient.pk), "ACTION") if data is not None else original_purposes.get(str(recipient.pk), "ACTION")}
                for recipient in recipients]
        return {"form": form, "original": self.original, "environments": environments,
                "environment_id": str(environment_id or ""), "project": projects[0] if len(projects) == 1 else None,
                "scope_error": scope_error, "rows": rows, "mode": request.GET.get("mode", "author"), "unavailable": [item["user"] for item in original_recipients if not item["available"]]}

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, self.context(request))

    def post(self, request, *args, **kwargs):
        context = self.context(request, request.POST)
        form = context["form"]
        if context["scope_error"]:
            form.add_error(None, context["scope_error"])
        elif form.is_valid():
            purposes = dict(form.cleaned_data["external_addresses"])
            for recipient in form.cleaned_data["recipients"]:
                purpose = request.POST.get("purpose_" + str(recipient.pk), "ACTION")
                if purpose not in CommunicationMessageRecipient.Purpose.values:
                    form.add_error(None, "Type de destinataire invalide.")
                    break
                purposes[str(recipient.pk)] = purpose
            if not form.errors:
                try:
                    CommunicationReplyService.send(
                        user=request.user, message_id=self.original.pk, body=form.cleaned_data["body"],
                        internal_recipients=form.cleaned_data["recipients"],
                        direct_email_recipients=list(form.cleaned_data["external_addresses"]),
                        recipient_purposes=purposes, environment_id=request.POST.get("environment") or None,
                        uploaded_files=request.FILES.getlist("attachments"),
                        document_version_ids=request.POST.getlist("document_versions"),
                        confirm_external_files=form.cleaned_data["confirm_external_files"],
                    )
                except ValidationError as error:
                    form.add_error(None, "; ".join(error.messages))
                else:
                    messages.success(request, "Réponse enregistrée ; les éventuels e-mails sont en attente d’envoi.")
                    return redirect("chantier:message-detail", conversation_pk=self.original.conversation_id)
        return render(request, self.template_name, context)
