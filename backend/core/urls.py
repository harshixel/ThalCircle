from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.login),
    path("register/", views.register),
    path("dashboard/", views.dashboard),
    path("patients/", views.add_patient),
    path("transfusions/", views.add_transfusion),
    path("transfusions/<int:pk>/close/", views.close_transfusion),
    path("invites/<int:pk>/respond/", views.respond),
    path("availability/", views.availability),
    path("stock/", views.update_stock),
    path("camps/", views.add_camp),
    path("simulate/", views.simulate),
]
