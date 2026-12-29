from django.urls import path

from . import views

app_name = 'organizations'

urlpatterns = [
    path('', views.OrganizationListCreateView.as_view(), name='list'),
    path('<slug:slug>/', views.OrganizationDetailView.as_view(), name='detail'),
]
