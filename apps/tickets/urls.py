from django.urls import path

from . import views

app_name = 'tickets'

# Inclus sous /organizations/{slug}/
urlpatterns = [
    path('tickets/', views.TicketListCreateView.as_view(), name='list'),
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('tickets/export/', views.TicketExportView.as_view(), name='export'),
    path('tickets/<int:number>/', views.TicketDetailView.as_view(), name='detail'),
    path('tickets/<int:number>/status/', views.TicketStatusView.as_view(), name='status'),
    path('tickets/<int:number>/assign/', views.TicketAssignView.as_view(), name='assign'),
    path('tickets/<int:number>/history/', views.TicketTimelineView.as_view(), name='history'),
    path('tickets/<int:number>/comments/', views.CommentListCreateView.as_view(), name='comments'),
    path(
        'tickets/<int:number>/comments/<uuid:pk>/',
        views.CommentDetailView.as_view(),
        name='comment-detail',
    ),
]
