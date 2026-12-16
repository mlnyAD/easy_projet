from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.communications.models import CommunicationMessageRecipient


@never_cache
@require_GET
def unread_status(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentification requise."}, status=401)
    recipients = CommunicationMessageRecipient.objects.filter(
        user=request.user,
        channel=CommunicationMessageRecipient.Channel.INTERNAL,
        read_at__isnull=True,
        message__is_active=True,
        message__conversation__is_active=True,
    ).exclude(message__user_deletions__user=request.user)
    latest = recipients.order_by("-message__created_at").values_list("message__created_at", flat=True).first()
    return JsonResponse({"count": recipients.count(), "latest": latest.isoformat() if latest else None})
