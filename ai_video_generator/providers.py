import json
import os
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


class ProviderError(RuntimeError):
    """A configured media or text provider failed its documented contract."""


def post_json(
    endpoint: str, api_key: str, payload: dict, timeout_seconds: int
) -> dict:
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise ProviderError(
            f"Provider request failed with HTTP status {error.code}."
        ) from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise ProviderError(f"Provider request failed: {error.reason if isinstance(error, urllib.error.URLError) else 'timed out'}.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProviderError("Provider returned a response that is not valid JSON.") from None

    if not isinstance(result, dict):
        raise ProviderError("Provider response must be a JSON object.")
    return result


def download_asset(url: str, destination: Path, timeout_seconds: int) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ProviderError("Provider asset URL must use HTTPS.")

    request = urllib.request.Request(url, headers={"User-Agent": "ai-video-generator/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            if urlparse(response.geturl()).scheme != "https":
                raise ProviderError("Provider asset redirected to a non-HTTPS URL.")
            size = 0
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=destination.parent, delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                try:
                    while chunk := response.read(1024 * 1024):
                        size += len(chunk)
                        if size > 2_000_000_000:
                            raise ProviderError("Provider asset exceeds the 2 GB limit.")
                        temporary.write(chunk)
                    if size == 0:
                        raise ProviderError("Provider returned an empty media asset.")
                    os.replace(temporary_path, destination)
                except Exception:
                    temporary_path.unlink(missing_ok=True)
                    raise
    except urllib.error.HTTPError as error:
        raise ProviderError(
            f"Media download failed with HTTP status {error.code}."
        ) from None
    except urllib.error.URLError:
        raise ProviderError("Media download failed due to a network error.") from None


def required_asset_url(result: dict, field: str) -> str:
    url = result.get(field)
    if not isinstance(url, str) or not url.strip():
        raise ProviderError(f"Provider response is missing the required {field!r} URL.")
    return url
