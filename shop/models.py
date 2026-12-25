from django.contrib.auth.models import User
from django.db import models as m


class Company(m.Model):
    name = m.CharField(max_length=100)
    gstin = m.CharField(max_length=15, unique=True)
    mobile = m.CharField(max_length=15)
    approved = m.BooleanField(default=False)

    def __str__(self):
        return self.name


class Profile(m.Model):
    user = m.OneToOneField(User, on_delete=m.CASCADE)
    company = m.ForeignKey(Company, on_delete=m.PROTECT, null=True, blank=True)
    role = m.CharField(max_length=20, choices=[(r,r) for r in ['Customer','Admin','Finance','Logistics','Super Admin']])

    def __str__(self):
        return f'{self.user} · {self.role}'


class Address(m.Model):
    company = m.ForeignKey(Company, on_delete=m.CASCADE)
    street = m.CharField(max_length=200)
    state = m.CharField(max_length=50)

    def __str__(self):
        return f'{self.street}, {self.state}'


class Product(m.Model):
    name = m.CharField(max_length=80)
    category = m.CharField(max_length=40)
    specs = m.CharField(max_length=140)
    artwork = m.CharField(max_length=30, default='book')
    image = m.ImageField(upload_to='products', blank=True)
    price = m.DecimalField(max_digits=10, decimal_places=2)
    gst = m.PositiveSmallIntegerField(default=18)
    stock = m.PositiveIntegerField()
    threshold = m.PositiveIntegerField(default=30)

    def __str__(self):
        return self.name


class Order(m.Model):
    company = m.ForeignKey(Company, on_delete=m.PROTECT)
    buyer = m.ForeignKey(User, on_delete=m.PROTECT)
    created = m.DateTimeField(auto_now_add=True)
    status = m.CharField(max_length=40)
    bill = m.JSONField()
    utr = m.CharField(max_length=64, unique=True, null=True)
    proof = m.FileField(upload_to='proofs/%Y/%m', blank=True)
    reason = m.CharField(max_length=300, blank=True)
    courier = m.CharField(max_length=80, blank=True)
    awb = m.CharField(max_length=80, blank=True)
    confirmed = m.DateTimeField(null=True)
    invoiced = m.DateTimeField(null=True)

    @property
    def number(self):
        return ('REQ' if self.bill['qty'] > 250 and self.status in ('Admin review','Contacted') else 'PI') + f'-{self.pk:05}'

    def __str__(self):
        return self.number


class Event(m.Model):
    created = m.DateTimeField(auto_now_add=True)
    actor = m.CharField(max_length=150)
    detail = m.TextField()
    order = m.ForeignKey(Order, null=True, on_delete=m.PROTECT)


class Message(m.Model):
    created = m.DateTimeField(auto_now_add=True)
    company = m.ForeignKey(Company, on_delete=m.PROTECT)
    sender = m.ForeignKey(User, on_delete=m.PROTECT)
    body = m.CharField(max_length=1000)


class StoredUpload(m.Model):
    name = m.CharField(max_length=255, unique=True)
    contents = m.BinaryField()
