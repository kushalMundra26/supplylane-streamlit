from django.contrib import admin
from .models import Company, Profile, Product, Address

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name','category','price','gst','stock','threshold']
    list_editable = ['price','gst','stock','threshold']

admin.site.register([Company, Profile, Address])
admin.site.site_header = 'Supplylane management'
