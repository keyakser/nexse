from django.urls import path

from nexse.members import views

urlpatterns = [
    path("auth/signup", views.signup),
    path("auth/login", views.login_view),
    path("auth/logout", views.logout_view),
    path("auth/me", views.me),
    path("auth/password", views.password),
    path("auth/delete", views.delete),
    path("review/next", views.review_next),
    path("review/<uuid:pk>", views.review_vote),
    path("review/<uuid:pk>/audio", views.review_audio),
    path("community/leaderboard", views.leaderboard),
    path("community/totals", views.totals),
]
