from django.urls import path
from .views import (
    JobListCreateView,
    JobDetailView,
    JobArchiveView,
    PublicJobListView,
    PublicJobDetailView,
)

urlpatterns = [
    path('', JobListCreateView.as_view(), name='job-list-create'),
    path('public/', PublicJobListView.as_view(), name='job-public-list'),
    path('public/<int:pk>/', PublicJobDetailView.as_view(), name='job-public-detail'),
    path('<int:pk>/', JobDetailView.as_view(), name='job-detail'),
    path('<int:pk>/archive/', JobArchiveView.as_view(), name='job-archive'),
]