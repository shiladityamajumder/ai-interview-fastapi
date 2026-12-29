"""Send generated input, valid and not, to every endpoint of a running server.

No request may cause a server error, and every response must match the published schema.
"""

import os
import socket
import subprocess
import sys
import time
from collections import defaultdict

import httpx
import pytest
import schemathesis
from hypothesis import HealthCheck, settings
from schemathesis.checks import not_a_server_error
from schemathesis.specs.openapi.checks import (
    content_type_conformance,
    response_schema_conformance,
    status_code_conformance,
)

from tests.conftest import prepared_interview

# The last test looks at what the first one did, so both need the same process.
pytestmark = pytest.mark.xdist_group("schema")


@pytest.fixture(scope="session")
def server(database):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    command = [sys.executable, "-m", "uvicorn", "--factory", "app.main:create_app"]
    # This many requests would only show that the rate limits work.
    environment = {**os.environ, "RATE_LIMITS": "false"}
    process = subprocess.Popen(
        [*command, "--port", str(port), "--log-level", "warning"], env=environment
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(150):
        try:
            httpx.get(f"{url}/health/live")
            break
        except httpx.TransportError:
            time.sleep(0.1)
    yield url
    process.terminate()
    process.wait()


@pytest.fixture
def openapi(server):
    return schemathesis.openapi.from_url(f"{server}/openapi.json")


FOR_RECRUITERS = ("/company", "/jobs", "/candidates", "/report", "/decision", "/retry")
ENDS_THE_SESSION = {("DELETE", "/api/v1/me"), ("DELETE", "/api/v1/auth/session")}


@pytest.fixture
async def people(recruiter, candidate, job):
    """Tokens of both kinds of user, and ids of things that exist."""
    interview = await prepared_interview(candidate, job)
    cv = (await candidate.get("/cvs")).json()["items"][0]
    return {
        "recruiter": recruiter.headers["Authorization"],
        "candidate": candidate.headers["Authorization"],
        "ids": {"job_id": job["id"], "cv_id": cv["id"], "interview_id": interview["id"]},
    }


@pytest.fixture(scope="session")
def seen():
    """Every status code that an endpoint returned."""
    return defaultdict(set)


schema = schemathesis.pytest.from_fixture("openapi")


@schema.parametrize()
@settings(
    max_examples=int(os.environ.get("FUZZ_EXAMPLES", "15")),
    deadline=None,
    derandomize=True,
    suppress_health_check=list(HealthCheck),
)
def test_api_matches_its_schema(case, people, seen):
    endpoint = (case.method, case.operation.path)
    path = case.operation.path.removesuffix("/{job_id}")
    case.headers["Authorization"] = people[
        "recruiter" if path.endswith(FOR_RECRUITERS) else "candidate"
    ]
    if endpoint in ENDS_THE_SESSION:  # which would leave nothing to test for the others
        case.headers["Authorization"] = "Bearer unknown"
    for name, value in people["ids"].items():
        if name in case.path_parameters and case.method != "DELETE":
            case.path_parameters[name] = value
    response = case.call()
    if response.status_code != 405:  # methods that do not exist are tried as well
        seen[endpoint].add(response.status_code)
    case.validate_response(
        response,
        checks=(
            not_a_server_error,
            status_code_conformance,
            content_type_conformance,
            response_schema_conformance,
        ),
    )


def test_the_requests_got_past_the_front_door(seen):
    """Otherwise the test above could pass while every answer is "sign in first"."""
    assert len(seen) > 20
    for endpoint, statuses in seen.items():
        if endpoint not in ENDS_THE_SESSION:
            assert statuses & {200, 201, 202, 204, 400, 404, 409, 415}, endpoint
            assert statuses != {401}, endpoint
