from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("nexse.core.urls")),
    path("api/v1/gazetteer/", include("nexse.gazetteer.urls")),
]
