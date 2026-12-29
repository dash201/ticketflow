from django.urls import path

from . import public_views as views

app_name = 'public'

# Inclus sous /public/
urlpatterns = [
    path('organizations/<slug:slug>/', views.PublicOrganizationView.as_view(), name='organization'),
    path(
        'organizations/<slug:slug>/tickets/',
        views.PublicTicketCreateView.as_view(),
        name='create-ticket',
    ),
    path('tickets/<str:token>/', views.GuestTicketView.as_view(), name='ticket'),
    path('tickets/<str:token>/comments/', views.GuestCommentView.as_view(), name='comments'),
    path('tickets/<str:token>/status/', views.GuestStatusView.as_view(), name='status'),
    path('tickets/<str:token>/claim/', views.ClaimTicketView.as_view(), name='claim'),
]
