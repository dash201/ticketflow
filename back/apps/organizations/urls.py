from django.urls import path

from . import views

app_name = 'organizations'

urlpatterns = [
    path('', views.OrganizationListCreateView.as_view(), name='list'),
    path('<slug:slug>/', views.OrganizationDetailView.as_view(), name='detail'),
    path('<slug:slug>/members/', views.MemberListView.as_view(), name='members'),
    path('<slug:slug>/members/<uuid:pk>/', views.MemberDetailView.as_view(), name='member-detail'),
    path('<slug:slug>/invite/', views.InviteView.as_view(), name='invite'),
    path('<slug:slug>/invitations/', views.InvitationListView.as_view(), name='invitations'),
    path(
        '<slug:slug>/invitations/<uuid:pk>/',
        views.InvitationDetailView.as_view(),
        name='invitation-detail',
    ),
]
