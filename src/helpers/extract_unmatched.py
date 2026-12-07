from typing import Any


def extract_unmatched(data: Any, path: str = "") -> list[dict[str, Any]]:
    results = []

    if isinstance(data, dict):
        status = data.get("status")

        if isinstance(status, str) and status.lower() not in {"met", "matched"}:
            results.append({
                "path": path,
                **data
            })

        for key, value in data.items():
            if isinstance(value, (dict, list)):
                results.extend(
                    extract_unmatched(value, f"{path}.{key}" if path else key)
                )

    elif isinstance(data, list):
        for index, item in enumerate(data):
            results.extend(
                extract_unmatched(item, f"{path}[{index}]")
            )

    return results
