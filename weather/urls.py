
from django.urls import path

from . import views
from .views import RegisterView
from .views import UserProfileView

urlpatterns = [
    # Home page
    path('', views.home, name='home'),

    path('login/', views.login_page, name='login_page'),
    path('register/', views.register_page, name='register_page'),
    path('dashboard/', views.dashboard, name='dashboard'),


    # Weather APIs
    path('api/weather/', views.weather_data, name='weather_data'),
    path('api/history/', views.weather_history, name='weather_history'),

    # Comparison and alerts
    path('api/compare/', views.compare_weather, name='compare_weather'),
    path('api/alerts/', views.weather_alerts, name='weather_alerts'),

    # User registration
    path('api/register/', RegisterView.as_view(), name='register'),
    path('api/profile/', UserProfileView.as_view(), name='profile'),
    path('api/favourites/', views.favorite_cities, name='favourites'),

path('api/favourites/<int:city_id>/', views.delete_favourite, name='delete_favourite'),
path('api/google-login/', views.google_login, name='google_login'),
]
