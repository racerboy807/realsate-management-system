from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('', views.login_choice, name='login_choice'),
    path('login/', views.user_login, name='user_login'),
    path('agent/login/', views.agent_login, name='agent_login'),
    path('register/', views.user_register, name='register'),
    path('logout/', views.user_logout, name='logout'),
]
