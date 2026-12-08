from django.urls import path

from nexse.atlas import views

urlpatterns = [
    path("provinces", views.provinces),
    path("provinces/<str:province>/districts", views.districts),
    path("kri", views.kri),
    path("units/<str:unit_id>", views.unit),
    path("prompts", views.prompts),
    path("wordmap", views.wordmap),
    path("spellings", views.spellings),
    path("search", views.search),
    path("random", views.random_unit),
    path("stats", views.stats),
    path("highlight", views.highlight),
]
