from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic import ListView

from apps.communications.trash_service import CommunicationTrashService


class CommunicationTrashListView(LoginRequiredMixin, ListView):
    template_name = "communications/trash.html"
    context_object_name = "deleted_messages"
    paginate_by = 20

    def get_queryset(self):
        return CommunicationTrashService.trash(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["source"] = "chantier" if self.request.GET.get("source") == "chantier" else "bureau"
        context["base_template"] = "chantier/base.html" if context["source"] == "chantier" else "layout/base.html"
        return context


class CommunicationTrashActionView(LoginRequiredMixin, View):
    http_method_names = ["post", "options"]

    def post(self, request, *, message_pk, action):
        actions = {"trash": CommunicationTrashService.move_to_trash, "restore": CommunicationTrashService.restore, "delete": CommunicationTrashService.delete_permanently}
        if action not in actions:
            raise Http404
        source = "chantier" if request.POST.get("source") == "chantier" else "bureau"
        if action == "delete" and request.POST.get("confirm") != "yes":
            state = CommunicationTrashService.trash(user=request.user).filter(message_id=message_pk).first()
            if state is None:
                raise Http404
            return render(request, "communications/trash_confirm.html", {
                "entry": state, "source": source,
                "base_template": "chantier/base.html" if source == "chantier" else "layout/base.html",
            })
        actions[action](user=request.user, message_id=message_pk)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": True})
        if action == "trash":
            return redirect("chantier:message-list" if source == "chantier" else "home")
        return redirect(reverse_trash(source))


class CommunicationTrashEmptyView(LoginRequiredMixin, View):
    http_method_names = ["post", "options"]

    def post(self, request):
        source = "chantier" if request.POST.get("source") == "chantier" else "bureau"
        if request.POST.get("confirm") != "yes":
            return render(request, "communications/trash_empty_confirm.html", {
                "source": source,
                "base_template": "chantier/base.html" if source == "chantier" else "layout/base.html",
                "message_count": CommunicationTrashService.trash(user=request.user).count(),
            })
        CommunicationTrashService.empty_trash(user=request.user)
        return redirect(reverse_trash(source))


def reverse_trash(source):
    from django.urls import reverse
    return reverse("communications:trash") + ("?source=chantier" if source == "chantier" else "")
