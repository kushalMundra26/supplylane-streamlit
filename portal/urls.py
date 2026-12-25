from django.contrib import admin
from django.urls import path
from shop import views

urlpatterns = [
    path('manage/',admin.site.urls),
    path('',views.home),
    path('login/',views.signin),
    path('register/',views.register),
    path('image/<int:pk>/',views.image),
    path('order/<int:pk>/',views.detail),
    path('order/<int:pk>/<str:doc>/',views.detail),
    path('<str:page>/',views.home),
]
