"""
Compare the firmware version recorded in the integration against the vendor's.

Storz & Bickel's web app asks their server which firmware is current before it
offers an update. This script asks the same endpoint on a schedule so the
integration never has to, and reports when the answer stops matching
`LATEST_KNOWN_FIRMWARE` or when the endpoint itself changes shape. A family
with no version recorded yet (nobody has verified its firmware) only has its
published version printed: there is nothing to compare it against, and an
issue kept open until someone owns the device would only be noise. Its endpoint
is still checked, so a failure or shape change is reported.

The Venty and Veazy endpoint answers per firmware signing key, so those
families are asked once per key and the newest version any key is offered is
taken as the published one (see SIGNED_FAMILIES).

Run by `.github/workflows/firmware-check.yml`. Uses only the standard library
so the workflow needs no dependency install. Exits non-zero when it has
something to report, and writes `status`, `title` and `body` to $GITHUB_OUTPUT.
"""

from __future__ import annotations

import ast
import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Final

# The endpoint each family's vendor app flow posts to, with the body that asks
# only for the current version numbers. ("version=false" on the Hybrid endpoint
# would return the firmware binary, which this check has no business
# downloading.) Keys are the DeviceFamily values used in `LATEST_KNOWN_FIRMWARE`.
#
# Since December 2026 the Venty/Veazy request also has to carry the device's
# serial number and the ID of the key its firmware is signed with (see
# `requestServerFirmwareVersion` in the web app's js/qvap.js); an empty serial
# is answered with `valid: 0`. The server only checks that the serial is well
# formed (VY/VZ and six digits), so an all-zero placeholder stands in for a
# real device.
ENDPOINTS: Final[dict[str, tuple[str, dict[str, str]]]] = {
    "volcano_hybrid": (
        "https://app.storz-bickel.com/firmwareHybrid",
        {"version": "true"},
    ),
    "venty": (
        "https://app.storz-bickel.com/firmware",
        {"device": "Venty", "action": "version", "serial": "VY000000"},
    ),
    "veazy": (
        "https://app.storz-bickel.com/firmware",
        {"device": "Veazy", "action": "version", "serial": "VZ000000"},
    ),
}
# Families whose endpoint answers per signing key. Different hardware revisions
# are signed with different keys and can be offered different firmware, so
# every key in SIGN_KEY_IDS is asked and the newest version any key is offered
# counts as the published one. A key the server has no firmware for answers
# with -1 in every version field. In December 2026 the live keys were 1 and 2
# for the Venty and 2 for the Veazy; the range leaves room for new ones.
SIGNED_FAMILIES: Final = frozenset({"venty", "veazy"})
SIGN_KEY_IDS: Final = range(16)
NO_FIRMWARE: Final = -1
FAMILY_LABELS: Final = {
    "volcano_hybrid": "Volcano Hybrid",
    "venty": "Venty",
    "veazy": "Veazy",
}
TIMEOUT_SECONDS: Final = 30
HTTP_OK: Final = 200
VALID: Final = 1
EXCERPT_CHARS: Final = 2000

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
FIRMWARE_MODULE: Final = (
    REPO_ROOT / "custom_components" / "volcano_hybrid" / "firmware.py"
)
CONSTANT_NAME: Final = "LATEST_KNOWN_FIRMWARE"

EXPECTED_SHAPE: Final = (
    "[{'valid': 1, 'majorApplication': int, 'minorApplication': int}]"
)


class CheckError(Exception):
    """A problem worth opening an issue about."""

    def __init__(self, status: str, title: str, body: str) -> None:
        """Record how the check failed."""
        super().__init__(title)
        self.status = status
        self.title = title
        self.body = body


def _excerpt(raw: str) -> str:
    """
    Quote a response body for an issue, bounded so it stays readable.

    The body comes from outside this repository, so the fence is made longer
    than any backtick run inside it: a response containing ``` must not be able
    to close the block and have the rest rendered as the issue's own markdown
    (links, images, @mentions — which GitHub does not notify inside code).
    """
    quoted = raw[:EXCERPT_CHARS]
    longest = max((len(run) for run in re.findall(r"`+", quoted)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{quoted}\n{fence}"


def _print_untrusted(text: str) -> None:
    """
    Print text that quotes a response, with workflow commands switched off.

    GitHub acts on `::command::` lines in a step's output, so a response that
    contains one could otherwise add a log annotation or mask, or change how
    the rest of the log is processed.
    """
    token = secrets.token_hex(16)
    print(f"::stop-commands::{token}")
    print(text)
    print(f"::{token}::")


def _schema_change(raw: str, family: str) -> CheckError:
    """Report that the endpoint no longer returns what this script expects."""
    body = (
        f"The response no longer looks like `{EXPECTED_SHAPE}`. The integration "
        "does not call this endpoint at runtime, so nothing is broken for "
        "users, but this check cannot tell whether new firmware shipped until "
        f"it is taught the new format.\n\nResponse was:\n\n{_excerpt(raw)}"
    )
    title = f"{FAMILY_LABELS[family]} firmware endpoint changed shape"
    return CheckError("schema-change", title, body)


def _endpoint_error(title: str, body: str) -> CheckError:
    """Report that the endpoint could not be reached or refused to answer."""
    return CheckError("endpoint-error", title, body)


def _format(version: tuple[int, int]) -> str:
    """Render a version the way Storz & Bickel write it."""
    return f"V{version[0]:02d}.{version[1]:02d}"


def read_recorded_versions() -> dict[str, tuple[int, int] | None]:
    """
    Read LATEST_KNOWN_FIRMWARE out of the integration.

    Parsed rather than imported so this runs without Home Assistant installed.
    A family with no verified firmware yet is recorded as None.
    """
    tree = ast.parse(FIRMWARE_MODULE.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        target = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target = node.target.id
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            first = node.targets[0]
            target = first.id if isinstance(first, ast.Name) else None
        if target == CONSTANT_NAME and node.value is not None:
            recorded = ast.literal_eval(node.value)
            return {
                family: None if version is None else (int(version[0]), int(version[1]))
                for family, version in recorded.items()
            }
    message = f"{CONSTANT_NAME} not found in {FIRMWARE_MODULE}"
    raise LookupError(message)


def fetch_published_version(family: str) -> tuple[int, int]:
    """Ask the vendor endpoint which firmware is current for a family."""
    if family not in SIGNED_FAMILIES:
        version = _request_version(family, ENDPOINTS[family][1])
        if version is None:
            # Only the signed families have a "nothing for this key" answer.
            no_version = json.dumps(
                [{"majorApplication": NO_FIRMWARE, "minorApplication": NO_FIRMWARE}]
            )
            raise _schema_change(no_version, family)
        return version

    by_key = fetch_versions_by_key(family)
    for key, version in by_key.items():
        print(f"{family}: signing key {key} is offered {_format(version)}")
    if not by_key:
        label = FAMILY_LABELS[family]
        endpoint = ENDPOINTS[family][0]
        body = (
            f"`POST {endpoint}` answered every signing key in "
            f"{SIGN_KEY_IDS.start}-{SIGN_KEY_IDS.stop - 1} with "
            f"`{NO_FIRMWARE}`, so it offers no firmware at all. The keys in use "
            "have probably moved past that range, or the request format changed "
            "again: compare `ENDPOINTS` with `requestServerFirmwareVersion` in "
            "the web app's `js/qvap.js`."
        )
        title = f"{label} firmware endpoint offers no firmware for any signing key"
        raise _endpoint_error(title, body)
    return max(by_key.values())


def fetch_versions_by_key(family: str) -> dict[int, tuple[int, int]]:
    """Ask a signed family's endpoint for each key, keeping the keys it serves."""
    request_body = ENDPOINTS[family][1]
    versions: dict[int, tuple[int, int]] = {}
    for key in SIGN_KEY_IDS:
        version = _request_version(family, request_body | {"signKeyID": str(key)})
        if version is not None:
            versions[key] = version
    return versions


def _request_version(
    family: str, request_body: dict[str, str]
) -> tuple[int, int] | None:
    """Post one version request and parse the answer."""
    endpoint = ENDPOINTS[family][0]
    label = FAMILY_LABELS[family]
    data = urllib.parse.urlencode(request_body).encode()
    request = urllib.request.Request(endpoint, data=data, method="POST")  # noqa: S310
    try:
        # The endpoints are fixed https literals, so the scheme cannot be
        # attacker controlled; S310 is about dynamic URLs.
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            status = response.status
            payload = response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        title = f"{label} firmware endpoint is unreachable"
        body = f"`POST {endpoint}` failed: `{err}`."
        raise _endpoint_error(title, body) from err

    if status != HTTP_OK:
        title = f"{label} firmware endpoint returned an error"
        body = f"`POST {endpoint}` responded with HTTP {status}."
        raise _endpoint_error(title, body)
    try:
        raw = payload.decode("utf-8")
    except UnicodeDecodeError as err:
        # Not text at all: report it as a shape change, quoting what we can.
        raise _schema_change(payload.decode("utf-8", "replace"), family) from err
    return _parse_response(raw, family)


def _decode(raw: str, family: str) -> dict[str, Any]:
    """Pull the single result object out of the response body."""
    try:
        payload = json.loads(raw)
        entry = payload[0]
    except (ValueError, TypeError, LookupError) as err:
        raise _schema_change(raw, family) from err
    if not isinstance(entry, dict):
        raise _schema_change(raw, family)
    return entry


def _parse_response(raw: str, family: str = "volcano_hybrid") -> tuple[int, int] | None:
    """
    Pull the version out of the endpoint's JSON, or report a shape change.

    None means the server has no firmware for what was asked (a signing key it
    does not serve).
    """
    entry = _decode(raw, family)

    try:
        valid = int(entry["valid"])
    except (ValueError, TypeError, LookupError) as err:
        raise _schema_change(raw, family) from err
    if valid != VALID:
        title = (
            f"{FAMILY_LABELS[family]} firmware endpoint reported an invalid response"
        )
        body = (
            f"The endpoint returned `valid != {VALID}`:\n\n{_excerpt(raw)}\n\n"
            "It answers this way when it rejects the request itself, which "
            "usually means the vendor app changed what it sends: compare "
            "`ENDPOINTS` in `scripts/check_firmware.py` with the request in the "
            "web app (`requestServerFirmwareVersion` in `js/qvap.js` for the "
            "Venty and Veazy)."
        )
        raise _endpoint_error(title, body)

    try:
        version = (int(entry["majorApplication"]), int(entry["minorApplication"]))
    except (ValueError, TypeError, LookupError) as err:
        raise _schema_change(raw, family) from err
    if version == (NO_FIRMWARE, NO_FIRMWARE):
        return None
    return version


def build_outdated_report(
    family: str, recorded: tuple[int, int], published: tuple[int, int]
) -> CheckError:
    """Describe a version mismatch and what to do about it."""
    label = FAMILY_LABELS[family]
    direction = "newer than" if published > recorded else "different from"
    body = (
        f"Storz & Bickel now publish **{_format(published)}** for the "
        f"{label}, which is {direction} the **{_format(recorded)}** "
        "recorded in `custom_components/volcano_hybrid/firmware.py`.\n\n"
        "Users are not affected until this is acted on: the integration "
        f"reports devices as up to date at {_format(recorded)} and never "
        "contacts this endpoint itself.\n\n"
        "To close this out:\n\n"
        "1. Flash the new firmware with the official web app "
        "(<https://app.storz-bickel.com/>).\n"
        "2. Check the integration still reads and controls the device — in "
        "particular the status registers, since new firmware can move bits.\n"
        f"3. Bump `{family}` in `{CONSTANT_NAME}` to `{published}` and note "
        "the supported firmware in `CHANGELOG.md`.\n"
    )
    return CheckError(
        "outdated",
        f"{label} firmware {_format(published)} is available",
        body,
    )


def write_outputs(status: str, title: str, body: str) -> None:
    """Publish the result to the workflow, when running inside one."""
    output = os.environ.get("GITHUB_OUTPUT")
    if not output:
        return
    with Path(output).open("a", encoding="utf-8") as handle:
        handle.write(f"status={status}\n")
        handle.write(f"title={title}\n")
        handle.write(f"body<<FIRMWARE_CHECK_EOF\n{body}\nFIRMWARE_CHECK_EOF\n")


def write_failures(failures: list[tuple[str, CheckError]]) -> None:
    """
    Publish every failing family to the workflow, when running inside one.

    One JSON array on a single line (json escapes the newlines in bodies), each
    entry holding the `<family>-<status>` label, title and body for one issue.
    """
    output = os.environ.get("GITHUB_OUTPUT")
    if not output:
        return
    entries = [
        {
            "status": f"{family}-{failure.status}",
            "title": failure.title,
            "body": failure.body,
        }
        for family, failure in failures
    ]
    with Path(output).open("a", encoding="utf-8") as handle:
        handle.write(f"failures={json.dumps(entries)}\n")


def _check_family(family: str, recorded: tuple[int, int] | None) -> str:
    """
    Check one family, returning what to print when nothing needs attention.

    Raises a CheckError when the published firmware or the endpoint does.
    """
    published = fetch_published_version(family)
    if recorded is None:
        # Nothing verified to compare against: informational only.
        return f"{family}: published {_format(published)}; no version recorded yet"
    if published != recorded:
        raise build_outdated_report(family, recorded, published)
    return f"{FAMILY_LABELS[family]} firmware matches the vendor endpoint."


def main() -> int:
    """Run the check for every family and report the outcome."""
    recorded = read_recorded_versions()
    failures: list[tuple[str, CheckError]] = []
    for family in ENDPOINTS:
        try:
            message = _check_family(family, recorded.get(family))
        except CheckError as failure:
            print(f"::warning::{failure.title}")
            _print_untrusted(failure.body)
            failures.append((family, failure))
        else:
            print(message)

    if failures:
        # Every failing family is reported: one family's permanent problem must
        # not hide another's. The workflow dedupes per `<family>-<status>`.
        write_failures(failures)
        return 1

    write_outputs("ok", "", "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
