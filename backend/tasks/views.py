import json
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import TaskInputSerializer
from .scoring import compute_scores_for_tasks, STRATEGIES
from django.http import QueryDict
from urllib.parse import unquote

class AnalyzeTasksAPIView(APIView):
    """
    POST /api/tasks/analyze/
    Body: { "strategy": "smart_balance", "tasks": [ {...}, ... ] }
    Optional: "weights": {"wU":..,"wI":..,"wE":..,"wD":..}
    """
    def post(self, request):
        data = request.data
        tasks_in = data.get("tasks")
        if tasks_in is None:
            return Response({"detail": "Provide 'tasks' list in the request body."}, status=status.HTTP_400_BAD_REQUEST)

        strategy = data.get("strategy", "smart_balance")
        weights = data.get("weights")

        # validate each task
        validated = []
        errors = {}
        for idx, t in enumerate(tasks_in):
            s = TaskInputSerializer(data=t)
            if not s.is_valid():
                errors[idx] = s.errors
            else:
                validated.append(s.validated_data)

        if errors:
            return Response({"detail": "validation error", "errors": errors}, status=status.HTTP_400_BAD_REQUEST)

        # compute scores
        tasks_out, meta = compute_scores_for_tasks(validated, strategy=strategy, weights=weights)
        return Response({"tasks": tasks_out, "meta": meta}, status=status.HTTP_200_OK)

class SuggestTasksAPIView(APIView):
    """
    GET /api/tasks/suggest/?tasks=<urlencoded-json>&strategy=smart_balance
    Returns top 3 tasks with explanations.
    """
    def _validate_and_score(self, tasks_in, strategy):
        """Shared helper for GET/POST styles."""
        # validate tasks
        validated = []
        errors = {}
        from .serializers import TaskInputSerializer
        for idx, t in enumerate(tasks_in):
            s = TaskInputSerializer(data=t)
            if not s.is_valid():
                errors[idx] = s.errors
            else:
                validated.append(s.validated_data)
        if errors:
            return Response({"detail": "validation error", "errors": errors}, status=status.HTTP_400_BAD_REQUEST)

        tasks_out, meta = compute_scores_for_tasks(validated, strategy=strategy)
        top3 = tasks_out[:3]
        # include clearer explanations for each
        for t in top3:
            t["why"] = t["explanation"]
        return Response({"suggestions": top3, "meta": meta}, status=status.HTTP_200_OK)

    def get(self, request):
        tasks_param = request.query_params.get("tasks")
        strategy = request.query_params.get("strategy", "smart_balance")
        if not tasks_param:
            return Response({
                "detail": "Provide tasks as URL-encoded JSON in `tasks` query param. Example: ?tasks=%5B%7B%22title%22%3A%22Fix%22%7D%5D"
            }, status=status.HTTP_400_BAD_REQUEST)
        try:
            # tasks_param may be URL-encoded; attempt to decode then parse
            decoded = unquote(tasks_param)
            tasks_in = json.loads(decoded)
        except Exception as e:
            return Response({"detail": "Could not parse tasks JSON from query parameter", "error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return self._validate_and_score(tasks_in, strategy)

    def post(self, request):
        """
        Optional convenience:
        POST /api/tasks/suggest/
        Body: { "tasks": [ ... ], "strategy": "smart_balance" }
        """
        data = request.data or {}
        tasks_in = data.get("tasks")
        if tasks_in is None:
            return Response({"detail": "Provide 'tasks' list in the request body."}, status=status.HTTP_400_BAD_REQUEST)
        strategy = data.get("strategy", "smart_balance")
        return self._validate_and_score(tasks_in, strategy)
