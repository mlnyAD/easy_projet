from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy

from apps.users.views import AccountUpdateView


class ChantierAccountView(LoginRequiredMixin, AccountUpdateView):
    """Compte personnel existant, présenté dans l'interface Chantier."""

    template_name = "chantier/account.html"
    success_url = reverse_lazy("chantier:home")
    cancel_url = reverse_lazy("chantier:home")
    form_header_back_label = "Retour à l’accueil"
    
    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["current_password"].widget.attrs["autocomplete"] = "off"
        return form
