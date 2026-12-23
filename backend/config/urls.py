from django.conf import settings
from django.http import HttpResponse
from django.urls import include, path


def index(request):
    return HttpResponse((settings.BASE_DIR / "webdist" / "index.html").read_text(encoding="utf-8"))


urlpatterns = [path("api/", include("core.urls")), path("", index)]
