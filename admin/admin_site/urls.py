from django.contrib import admin
from django.urls import path

from hhdata.views import poll_notifications

urlpatterns = [
    path("admin/hhdata/notifications/poll/", poll_notifications, name="hhdata_poll_notifications"),
    path("admin/", admin.site.urls),
]
