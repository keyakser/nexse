from django.urls import path

from nexse.gazetteer import views

urlpatterns = [
    path("countries", views.countries),
    path("countries/<str:country>/provinces", views.provinces),
    path("provinces/<str:province>/districts", views.districts),
]
