import logging

from rest_framework.decorators import api_view
from rest_framework.response import Response

from .clients.errors import NotConfigured, UpstreamError
from .serializers import PlanRequestSerializer
from .services import PlanError, plan_trip

logger = logging.getLogger(__name__)


def _error(message: str, status: int) -> Response:
    return Response({"error": message}, status=status)


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["POST"])
def plan(request):
    serializer = PlanRequestSerializer(data=request.data)
    if not serializer.is_valid():
        field, messages = next(iter(serializer.errors.items()))
        return _error(f"{field}: {messages[0]}", 400)
    data = serializer.validated_data
    try:
        result = plan_trip(
            data["origin"], data["destination"], data["departAt"], data["loadLbs"], int(data["intervalMiles"])
        )
    except PlanError as error:
        return _error(str(error), 400)
    except NotConfigured as error:
        return _error(str(error), 503)
    except UpstreamError as error:
        logger.warning("Upstream failure: %s", error)
        return _error(str(error), 502)
    return Response(result)
