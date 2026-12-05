from django.shortcuts import redirect
from django.http import JsonResponse

from apps.chantier.reply_views import ChantierMessageReplyView


class CommunicationReplyView(ChantierMessageReplyView):
    """Même traitement que Chantier, présenté dans l'interface Bureau."""

    template_name = "communications/message_reply.html"

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 302 and request.user.is_authenticated:
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse({"ok": True})
            return redirect("communications:inbox")
        return response
