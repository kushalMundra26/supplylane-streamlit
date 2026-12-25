from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from .models import StoredUpload


class DatabaseFiles(Storage):
    def _open(self, name, mode='rb'):
        return ContentFile(bytes(StoredUpload.objects.get(name=name).contents), name=name)

    def _save(self, name, content):
        StoredUpload.objects.create(name=name, contents=content.read())
        return name

    def exists(self, name):
        return StoredUpload.objects.filter(name=name).exists()

    def size(self, name):
        return len(StoredUpload.objects.only('contents').get(name=name).contents)

    def delete(self, name):
        StoredUpload.objects.filter(name=name).delete()

    def url(self, name):
        from .models import Product
        return f'/image/{Product.objects.get(image=name).pk}/'
