from django import template

from nexse.core import dashboard

register = template.Library()


@register.inclusion_tag("admin/nexse/dashboard.html")
def nexse_dashboard() -> dict:
    return dashboard.context()
