from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from nexse.atlas import views as atlas
from nexse.contributions import views as contrib
from nexse.core import translations
from nexse.prompts import views as prompts
from nexse.releases import views as releases

urlpatterns = [
    path("admin/translations/", admin.site.admin_view(translations.status), name="translations"),
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("validate/", include("nexse.validation.urls")),
    path("api/v1/", include("nexse.core.urls")),
    path("api/v1/gazetteer/", include("nexse.gazetteer.urls")),
    path("api/v1/map/", include("nexse.atlas.urls")),
    path("api/v1/", include("nexse.members.urls")),
    path("api/v1/audio/<uuid:pk>", atlas.audio),
    path("api/v1/prompts/session", prompts.session),
    path("api/v1/contributions", contrib.create),
    path("api/v1/uploads", contrib.start_upload),
    path("api/v1/uploads/<str:upload_id>", contrib.upload),
    path("api/v1/uploads/<str:upload_id>/complete", contrib.complete),
    path("api/v1/suggestions", contrib.suggestion),
    path("api/v1/withdraw", contrib.withdraw),
    path("api/v1/releases", releases.releases),
]
# Prompt pictures (openly licensed). Audio is never served from MEDIA.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
