from django.urls import path

from . import views

app_name = 'tickets'

# Inclus sous /organizations/{slug}/
urlpatterns = [
    path('tickets/', views.TicketListCreateView.as_view(), name='list'),
    path('tickets/<int:number>/', views.TicketDetailView.as_view(), name='detail'),
    path('tickets/<int:number>/status/', views.TicketStatusView.as_view(), name='status'),
    path('tickets/<int:number>/assign/', views.TicketAssignView.as_view(), name='assign'),
]
