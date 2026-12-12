# --- Example -------------------------------------------------------------------
# router.register("examples", ViewSetExample)              # /examples/ and /examples/{id}/
# path("stats/", APIViewExample.as_view(), name="stats"),  # goes inside urlpatterns
# -------------------------------------------------------------------------------
from django.urls import path
from rest_framework.routers import SimpleRouter
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

from tracker.views import ConceptViewSet, ConversationViewSet

router = SimpleRouter()

router.register("concepts", ConceptViewSet)
router.register("conversations", ConversationViewSet)

urlpatterns = [
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="docs",
    ),
    *router.urls,
]