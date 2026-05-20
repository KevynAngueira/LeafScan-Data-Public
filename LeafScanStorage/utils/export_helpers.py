
from datetime import datetime, timezone

def filter_by_collector_name(
    field_manifests,
    collector_name
):
    return [
        f for f in field_manifests
        if f["config"].get("meta", {}).get("collector_name") == collector_name
    ]

def filter_by_collector(field_manifests, collector_id):
    return [
        f for f in field_manifests
        if f["config"].get("meta", {}).get("collector_id") == collector_id
    ]

def filter_last_x_fields(field_manifests, count):

    def parse_timestamp(field):
        ts = field["data"].get("last_updated")

        if not ts:
            return datetime.min.replace(tzinfo=timezone.utc)

        try:
            return datetime.fromisoformat(
                ts.replace("Z", "+00:00")
            )

        except Exception:
            return datetime.min.replace(tzinfo=timezone.utc)

    sorted_fields = sorted(
        field_manifests,
        key=parse_timestamp,
        reverse=True
    )

    return sorted_fields[:count]

EXPORT_FILTERS = {
    "collector_name": {
        "func": filter_by_collector_name,
        "params": ["collector_name"]
    },

    "collector_id": {
        "func": filter_by_collector,
        "params": ["collector_id"]
    },

    "last_x_fields": {
        "func": filter_last_x_fields,
        "params": ["count"]
    }
}

def apply_export_filters(
    field_manifests,
    filters,
    filter_params
):
    filters = filters or []
    filter_params = filter_params or {}

    for filter_name in filters:
        config = EXPORT_FILTERS.get(filter_name)

        if not config:
            raise ValueError(
                f"Unknown export filter: {filter_name}"
            )

        func = config["func"]
        required_params = config["params"]

        resolved_params = []

        for param_name in required_params:
            if param_name not in filter_params:
                raise ValueError(
                    f"Missing parameter '{param_name}' "
                    f"for filter '{filter_name}'"
                )

            resolved_params.append(
                filter_params[param_name]
            )

        field_manifests = func(
            field_manifests,
            *resolved_params
        )

    return field_manifests