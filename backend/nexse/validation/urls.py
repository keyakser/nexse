from django.urls import path

from nexse.validation import views

app_name = "validation"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("review/", views.review_next, name="review"),
    path("recordings/<uuid:pk>/", views.recording_detail, name="recording"),
    path("audio/<uuid:pk>", views.audio, name="audio"),
    path("variants/", views.variants_index, name="variants"),
    path("variants/<int:prompt_id>/", views.variants_prompt, name="variants_prompt"),
    path("flags/", views.flags, name="flags"),
    path("flags/<int:pk>/resolve", views.resolve_flag, name="resolve_flag"),
]
