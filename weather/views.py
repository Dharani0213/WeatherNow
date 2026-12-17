import requests as http_requests
import json

from django.shortcuts import render,redirect
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.utils import timezone

from .models import WeatherHistory
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny

from .serializers import RegisterSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import FavoriteCity
from .serializers import FavoriteCitySerializer
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.models import User
from django.conf import settings
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.decorators import (
    api_view,
    permission_classes,
    authentication_classes
)
from rest_framework.permissions import AllowAny


# HOME PAGE

def home(request):
    return redirect('login_page')

def login_page(request):
    return render(request, 'weather/login.html')

def register_page(request):
    return render(request, 'weather/register.html')

def dashboard(request):
    return render(request, 'weather/index.html')



# REAL-TIME WEATHER API
@require_GET
def weather_data(request):

    city = request.GET.get('city', 'Bengaluru').strip()

    latitude = request.GET.get('lat')
    longitude = request.GET.get('lon')

    try:

        # STEP 1: GET LOCATION DETAILS

        if latitude is not None or longitude is not None:

            if latitude is None or longitude is None:
                return JsonResponse(
                    {'error': 'Both latitude and longitude are required'},
                    status=400
                )

            latitude = float(latitude)
            longitude = float(longitude)

            if not (-90 <= latitude <= 90):
                return JsonResponse(
                    {'error': 'Invalid latitude'},
                    status=400
                )

            if not (-180 <= longitude <= 180):
                return JsonResponse(
                    {'error': 'Invalid longitude'},
                    status=400
                )

            city_name = "Your Location"
            country = ""

        else:

            if not city:
                return JsonResponse(
                    {'error': 'Please enter a city name'},
                    status=400
                )

            geo_url = (
                "https://geocoding-api.open-meteo.com/v1/search"
            )

            geo_response = http_requests.get(
                geo_url,
                params={
                    'name': city,
                    'count': 1,
                    'language': 'en',
                    'format': 'json'
                },
                timeout=10
            )

            geo_response.raise_for_status()

            geo_data = geo_response.json()

            results = geo_data.get('results', [])

            if not results:
                return JsonResponse(
                    {'error': 'City not found'},
                    status=404
                )

            location = results[0]

            latitude = location['latitude']
            longitude = location['longitude']

            city_name = location['name']
            country = location.get('country', '')

        # STEP 2: FETCH WEATHER DATA

        weather_url = (
            "https://api.open-meteo.com/v1/forecast"
        )

        weather_response = http_requests.get(
            weather_url,
            params={

                'latitude': latitude,
                'longitude': longitude,

                'current': (
                    'temperature_2m,'
                    'relative_humidity_2m,'
                    'apparent_temperature,'
                    'precipitation,'
                    'weather_code,'
                    'wind_speed_10m'
                ),

                'hourly': (
                    'temperature_2m,'
                    'relative_humidity_2m,'
                    'precipitation_probability'
                ),

                'daily': (
                    'weather_code,'
                    'temperature_2m_max,'
                    'temperature_2m_min,'
                    'sunrise,'
                    'sunset'
                ),

                'timezone': 'auto',
                'forecast_days': 7

            },
            timeout=10
        )

        weather_response.raise_for_status()

        data = weather_response.json()

        # STEP 3: CURRENT WEATHER

        current = data.get('current', {})

        # STEP 4: SAVE WEATHER HISTORY IN SQLITE

        WeatherHistory.objects.create(

            city=city_name,

            temperature=current.get(
                'temperature_2m', 0
            ),

            humidity=current.get(
                'relative_humidity_2m', 0
            ),

            wind_speed=current.get(
                'wind_speed_10m', 0
            )

        )

        # STEP 5: RETURN WEATHER DATA

        return JsonResponse({

            'city': city_name,

            'country': country,

            'current_weather': current,

            'hourly_forecast': data.get(
                'hourly', {}
            ),

            'daily_forecast': data.get(
                'daily', {}
            ),

            'last_updated': timezone.localtime().strftime(
                '%d-%m-%Y %I:%M %p'
            )

        })

    except ValueError:

        return JsonResponse(
            {'error': 'Invalid location coordinates'},
            status=400
        )

    except http_requests.RequestException:

        return JsonResponse(
            {'error': 'Weather service unavailable. Try again.'},
            status=503
        )


# WEATHER SEARCH HISTORY API
@require_GET
def weather_history(request):

    history = WeatherHistory.objects.order_by(
        '-searched_at'
    )[:20]

    records = []

    for item in history:

        records.append({

            'city': item.city,

            'temperature': item.temperature,

            'humidity': item.humidity,

            'wind_speed': item.wind_speed,

            'searched_at': timezone.localtime(
                item.searched_at
            ).strftime('%d-%m-%Y %I:%M %p')

        })

    return JsonResponse({

        'total_records': len(records),

        'history': records

    })
# WEATHER COMPARISON API

def compare_weather(request):

    city1 = request.GET.get('city1', 'Bengaluru')
    city2 = request.GET.get('city2', 'Chennai')

    def get_city_weather(city):

        geo_response = http_requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={
                'name': city,
                'count': 1,
                'language': 'en',
                'format': 'json'
            },
            timeout=10
        )

        geo_response.raise_for_status()

        results = geo_response.json().get('results', [])

        if not results:
            return None

        location = results[0]

        response = http_requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                'latitude': location['latitude'],
                'longitude': location['longitude'],
                'current': (
                    'temperature_2m,'
                    'relative_humidity_2m,'
                    'wind_speed_10m,'
                    'precipitation'
                ),
                'daily': (
                    'temperature_2m_max,'
                    'temperature_2m_min,'
                    'sunrise,sunset'
                ),
                'timezone': 'auto'
            },
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        return {
            'city': location['name'],
            'country': location.get('country', ''),
            'current': data.get('current', {}),
            'daily': data.get('daily', {})
        }

    try:

        weather1 = get_city_weather(city1)
        weather2 = get_city_weather(city2)

        if not weather1 or not weather2:

            return JsonResponse(
                {'error': 'One or both cities not found'},
                status=404
            )

        return JsonResponse({
            'city1': weather1,
            'city2': weather2
        })

    except http_requests.RequestException:

        return JsonResponse(
            {'error': 'Weather service unavailable'},
            status=503
        )


# WEATHER ALERT API

def weather_alerts(request):

    city = request.GET.get('city', 'Bengaluru')

    try:

        geo_response = http_requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={
                'name': city,
                'count': 1,
                'language': 'en',
                'format': 'json'
            },
            timeout=10
        )

        geo_response.raise_for_status()

        results = geo_response.json().get('results', [])

        if not results:

            return JsonResponse(
                {'error': 'City not found'},
                status=404
            )

        location = results[0]

        response = http_requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                'latitude': location['latitude'],
                'longitude': location['longitude'],
                'current': (
                    'temperature_2m,'
                    'precipitation,'
                    'weather_code'
                ),
                'hourly': (
                    'precipitation_probability,'
                    'temperature_2m'
                ),
                'forecast_days': 1,
                'timezone': 'auto'
            },
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        current = data.get('current', {})
        hourly = data.get('hourly', {})

        alerts = []

        temperature = current.get('temperature_2m', 0)

        if temperature >= 40:

            alerts.append({
                'type': 'Extreme Heat',
                'message': 'Very high temperature. Stay hydrated.'
            })

        precipitation = current.get('precipitation', 0)

        if precipitation >= 10:

            alerts.append({
                'type': 'Heavy Rain',
                'message': 'Heavy rainfall detected.'
            })

        rain_probability = max(
            hourly.get('precipitation_probability') or [0]
        )

        if rain_probability >= 80:

            alerts.append({
                'type': 'Rain Warning',
                'message': 'High probability of rain in the forecast.'
            })

        return JsonResponse({
            'city': location['name'],
            'temperature': temperature,
            'alerts': alerts,
            'message': (
                'No threshold-based alerts currently.'
                if not alerts else 'Weather alerts available.'
            )
        })

    except http_requests.RequestException:

        return JsonResponse(
            {'error': 'Unable to fetch weather alerts'},
            status=503
        )
    
# USER REGISTRATION API

class RegisterView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        serializer = RegisterSerializer(
            data=request.data
        )

        if serializer.is_valid():

            serializer.save()

            return Response(
                {
                    'message': 'Registration successful',
                    'user': serializer.data
                },
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )# PROTECTED USER PROFILE API

class UserProfileView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        return Response({
            "message": "You are successfully authenticated!",
            "username": request.user.username,
            "email": request.user.email,
            "user_id": request.user.id
        })
# =================================
# USER FAVOURITE CITIES API
# =================================

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def favorite_cities(request):

    # GET - DISPLAY FAVOURITES

    if request.method == 'GET':

        cities = FavoriteCity.objects.filter(
            user=request.user
        ).order_by('-added_at')

        serializer = FavoriteCitySerializer(
            cities,
            many=True
        )

        return Response({
            "username": request.user.username,
            "total_favourites": cities.count(),
            "favourites": serializer.data
        })


    # POST - ADD FAVOURITE

    elif request.method == 'POST':

        city = request.data.get('city', '').strip()

        if not city:
            return Response(
                {"error": "City name is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if FavoriteCity.objects.filter(
            user=request.user,
            city__iexact=city
        ).exists():

            return Response(
                {"message": "City already in favourites"},
                status=status.HTTP_400_BAD_REQUEST
            )

        favourite = FavoriteCity.objects.create(
            user=request.user,
            city=city
        )

        serializer = FavoriteCitySerializer(favourite)

        return Response(
            {
                "message": "Favourite city added successfully",
                "favourite": serializer.data
            },
            status=status.HTTP_201_CREATED
        )


# DELETE FAVOURITE CITY

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_favourite(request, city_id):

    try:

        favourite = FavoriteCity.objects.get(
            id=city_id,
            user=request.user
        )

        favourite.delete()

        return Response({
            "message": "Favourite city deleted successfully"
        })

    except FavoriteCity.DoesNotExist:

        return Response(
            {"error": "Favourite city not found"},
            status=status.HTTP_404_NOT_FOUND
        )

@csrf_exempt
@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def google_login(request):

    token = request.data.get("credential")

    if not token:
        return Response(
            {"error": "Google credential missing"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        # Verify Google ID token
        idinfo = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID,
            clock_skew_in_seconds=10
        )

        # Get Google user details
        email = idinfo.get("email")
        email_verified = idinfo.get("email_verified", False)

        if not email or not email_verified:
            return Response(
                {"error": "Google email is not verified"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Find or create Django user
        user = User.objects.filter(email__iexact=email).first()

        if not user:
            username = email.split("@")[0][:150]

            # Ensure username is unique
            base_username = username
            count = 1

            while User.objects.filter(username=username).exists():
                suffix = str(count)
                username = base_username[:150 - len(suffix)] + suffix
                count += 1

            user = User.objects.create_user(
                username=username,
                email=email,
                password=None
            )

        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)

        return Response({
            "message": "Google login successful",
            "username": user.username,
            "email": user.email,
            "refresh": str(refresh),
            "access": str(refresh.access_token)
        }, status=status.HTTP_200_OK)

    except ValueError as e:
        print("GOOGLE TOKEN ERROR:", repr(e))

        return Response({
            "error": "Invalid Google token",
            "detail": str(e)
        }, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        print("GOOGLE LOGIN ERROR:", repr(e))

        return Response({
            "error": "Google login failed",
            "detail": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
