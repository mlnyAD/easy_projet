from django import template

from apps.core.navigation import build_sidebar

register = template.Library()


@register.simple_tag(takes_context=True)
def ep_sidebar_sections(context):
    """Sections du menu latéral (voir apps/core/navigation.py)."""

    return build_sidebar(context["request"])
