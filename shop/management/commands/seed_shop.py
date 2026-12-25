from django.core.management.base import BaseCommand
from shop.models import Product, Profile, User

class Command(BaseCommand):
    def handle(self, **kwargs):
        for u in User.objects.filter(is_superuser=True):
            Profile.objects.get_or_create(user=u, defaults={'role':'Super Admin'})
        for art,name,cat,spec,price,stock in [
            ('bottle','Summit insulated bottle','Drinkware','750 ml · Double-wall steel',645,420),
            ('book','Classic hardcover journal','Stationery','A5 · 192 ruled pages',235,680),
            ('bag','Metro laptop backpack','Bags','22 L · Fits 15.6″ laptops',1290,315),
            ('mug','Studio ceramic mug','Drinkware','350 ml · Matte finish',175,245),
            ('pen','Executive rollerball pen','Stationery','Black ink · Metal barrel',125,810),
            ('tote','Everyday canvas tote','Bags','12 oz · Natural cotton',295,24)]:
            Product.objects.get_or_create(artwork=art,defaults=dict(name=name,category=cat,specs=spec,price=price,stock=stock))
