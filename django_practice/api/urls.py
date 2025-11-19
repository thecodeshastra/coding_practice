from django.urls import path, include
from . import views
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register('employees', views.EmployeeViewSet, basename='employee')
router.register('students', views.StudentViewSet, basename='student')

urlpatterns = [

    # # default path views for Employee
    # path('students/', views.students_view),
    # path('students/<int:pk>/', views.student_detail_view),
    # path('employees/', views.Employees.as_view()),
    # path('employees/<int:pk>/', views.EmployeeDetail.as_view()),

    # router based urls for ViewSet
    path('', include(router.urls)),

    # blogs app urls
    path('blogs/', views.BlogsView.as_view()),
    path('comments/', views.CommentsView.as_view()),
    path('blogs/<int:pk>/', views.BlogDetailView.as_view()),
    path('comments/<int:pk>/', views.CommentDetailView.as_view()),
    path('blogs/<int:blog_id>/comments/', views.BlogCommentsView.as_view()),
]