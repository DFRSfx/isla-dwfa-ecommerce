from http import HTTPStatus

from rest_framework.views import exception_handler


def _flatten_errors(name, value):
    """
    Turns DRF's nested error structure into flat ``invalid_params`` entries.

    ``{"items": [{}, {"quantity": ["Only 3 in stock."]}]}`` becomes
    ``[{"name": "items[1].quantity", "reason": "Only 3 in stock."}]``: nested
    serializers get dotted names, list positions get ``[i]``, and the empty
    dicts DRF emits for valid list items are dropped. Recent DRF reports
    ``many=True`` errors as ``{1: {...}}`` (only the failing positions); integer
    keys get the same ``[i]`` form as list positions.
    """
    if isinstance(value, dict):
        return [
            param
            for key, sub in value.items()
            for param in _flatten_errors(
                f"{name}[{key}]" if isinstance(key, int) else f"{name}.{key}", sub
            )
        ]
    if isinstance(value, (list, tuple)):
        if any(isinstance(v, (dict, list, tuple)) for v in value):
            return [
                param
                for i, sub in enumerate(value)
                for param in _flatten_errors(f"{name}[{i}]", sub)
            ]
        return [{"name": name, "reason": str(msg)} for msg in value]
    return [{"name": name, "reason": str(value)}]


def problem_details_exception_handler(exc, context):
    """
    RFC 9457 (Problem Details for HTTP APIs) custom exception handler for DRF.
    Produces application/problem+json responses with standard members
    (type, title, status, detail, instance, invalid_params) while maintaining
    full backward compatibility with direct field error lookups.
    """
    response = exception_handler(exc, context)

    if response is None:
        return None

    status_code = response.status_code
    try:
        http_status = HTTPStatus(status_code)
        title = http_status.phrase
    except ValueError:
        title = "HTTP Error"

    request = context.get("request")
    instance = request.get_full_path() if request else None

    problem = {
        "type": "https://datatracker.ietf.org/doc/html/rfc9457",
        "title": title,
        "status": status_code,
        "instance": instance,
    }

    data = response.data
    invalid_params = []

    if isinstance(data, dict):
        if "detail" in data:
            problem["detail"] = str(data["detail"])
        else:
            problem["detail"] = "One or more validation errors occurred."

        for key, val in data.items():
            if key in ("type", "title", "status", "instance", "invalid_params", "detail"):
                continue
            invalid_params.extend(_flatten_errors(str(key), val))
            # Preserve original key for field-level test compatibility
            problem[key] = val

        if invalid_params:
            problem["invalid_params"] = invalid_params

    elif isinstance(data, (list, tuple)):
        problem["detail"] = "; ".join(str(d) for d in data)
        problem["errors"] = list(data)
    else:
        problem["detail"] = str(data)

    response.data = problem
    # DRF writes Content-Type from `response.content_type` when the response is rendered,
    # overwriting a header set here; set both so the media type survives rendering.
    response.content_type = "application/problem+json"
    response["Content-Type"] = "application/problem+json"
    return response
