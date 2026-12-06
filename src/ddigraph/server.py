"""HTTP API over ddigraph's public functions (the ``api`` extra).

``/detect``, ``/preview``, ``/validate`` and ``/export`` take an uploaded file
and need no database. ``/load`` and ``/bootstrap`` write to the configured
Neo4j, so they need ``Authorization: Bearer <DDIGRAPH_API_TOKEN>``. They
answer 202 at once with a job id. One worker runs the jobs in order, calling
:func:`ddigraph.load` and :func:`ddigraph.bootstrap` in a thread so the
server keeps answering, and ``/jobs/{job_id}`` reports how each job went.
``/health`` reports whether Neo4j answers.

With a token set, the read endpoints need it too, unless
``DDIGRAPH_API_PUBLIC_READS`` is true; so do ``/docs``, ``/redoc`` and
``/openapi.json``. Every endpoint but ``/health`` counts toward a limit of
``DDIGRAPH_API_RATE_LIMIT`` requests a minute per client. :class:`_APIGate`
applies the limit, the token and the upload size from the request's headers,
before the body is read.

FastAPI, Starlette and uvicorn are imported inside :func:`create_app`,
:func:`run` and the functions they call, so ``import ddigraph.server`` works
on a base install.

This module does not use ``from __future__ import annotations``: FastAPI reads
the endpoint annotations at runtime, and the endpoints are defined inside
:func:`create_app`, where the lazily imported names live.
"""

import asyncio
import contextlib
import dataclasses
import math
import re
import secrets
import shutil
import tempfile
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Annotated, Any, Literal

import msgspec
from neo4j import AsyncGraphDatabase

import ddigraph
from ddigraph.config import Settings, driver_kwargs
from ddigraph.exporter import DIRECTORY_FORMATS, EXTENSIONS
from ddigraph.logging import get_logger
from ddigraph.paths import default_dataset_id
from ddigraph.validation import SchemaUnavailableError, is_rdf_path, validate

if TYPE_CHECKING:
    from fastapi import FastAPI, Request, UploadFile
    from fastapi.responses import JSONResponse
    from starlette.datastructures import Headers
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = get_logger(__name__)

#: Seconds ``/health`` waits for Neo4j before reporting it unreachable.
HEALTH_TIMEOUT_S = 3.0

#: Finished jobs that ``/jobs/{job_id}`` remembers. Queued and running jobs
#: are always kept; past this many, the oldest finished ones are forgotten.
MAX_JOBS = 100

#: How many jobs may wait or run at once. Each waiting load keeps its upload
#: on disk, so past this ``/load`` and ``/bootstrap`` answer 503.
MAX_PENDING_JOBS = 10

#: Seconds a client is told to wait when the queue is full.
QUEUE_FULL_RETRY_AFTER = 30

#: Clients the rate limiter tracks before it forgets those with a full bucket.
MAX_TRACKED_CLIENTS = 10_000

#: The ``error`` of a job that failed for a reason other than its input.
UNEXPECTED_ERROR = "The job failed with an unexpected error; the server log has the details"

#: The ``error`` of a job that the server stopped before it finished.
STOPPED_ERROR = "The server stopped before the job finished"

#: Bytes a request body may carry beyond ``DDIGRAPH_API_MAX_UPLOAD_MB``, for
#: the multipart boundaries and part headers around the file. Past that,
#: :class:`_APIGate` answers 413 without reading the body.
FORM_OVERHEAD_BYTES = 64 * 1024

#: The ``detail`` of a 401.
WRONG_TOKEN = "Missing or wrong bearer token"

#: The ``detail`` of a 403 from a write endpoint while no token is set.
WRITES_OFF = "Set DDIGRAPH_API_TOKEN to enable /load, /bootstrap and /jobs"

#: Media type per ``/preview`` format.
PREVIEW_MEDIA_TYPES: dict[str, str] = {
    "text": "text/plain",
    "mermaid": "text/plain",
    "html": "text/html",
}

#: Media type per ``/export`` format. The :data:`~ddigraph.exporter.DIRECTORY_FORMATS`
#: write a directory, so they are not served.
EXPORT_MEDIA_TYPES: dict[str, str] = {
    "turtle": "text/turtle",
    "ntriples": "application/n-triples",
    "jsonld": "application/ld+json",
    "rdfxml": "application/rdf+xml",
    "json": "application/json",
}

#: Errors that mean "this input or option is wrong", answered with 400.
#: ``SyntaxError`` covers ``lxml``'s ``XMLSyntaxError``; ``ImportError`` a missing extra.
#: A job that fails with one of them reports its message.
CLIENT_ERRORS: tuple[type[Exception], ...] = (
    ValueError,
    SyntaxError,
    ImportError,
    SchemaUnavailableError,
)

JobStatus = Literal["queued", "running", "succeeded", "failed"]

#: What a request needs: nothing (``/health``), read access or write access.
Access = Literal["open", "read", "write"]

_CHUNK_BYTES = 1024 * 1024
_ROUNDING_SLACK = 1e-9
_SAFE_SUFFIX = re.compile(r"\.[A-Za-z0-9]{1,16}")
_TEMP_PREFIX = "ddigraph-api-"


def _upload_name(filename: str | None) -> str:
    """Return the name an upload is saved under: ``upload`` plus its suffix.

    Only the suffix is kept, because RDF input is recognised by extension.
    A suffix with anything but letters and digits is dropped.
    """
    suffix = PurePath(filename or "").suffix
    return "upload" + (suffix if _SAFE_SUFFIX.fullmatch(suffix) else "")


def _too_large(max_mb: int) -> str:
    """Return the ``detail`` of a 413."""
    return f"Upload is larger than {max_mb} MB. Raise DDIGRAPH_API_MAX_UPLOAD_MB to accept it."


def _copy_upload(upload: "UploadFile", directory: Path, max_mb: int) -> Path:
    """Copy an upload into ``directory`` and return the new file's path.

    Raises:
        HTTPException: 413 once the upload passes ``max_mb`` megabytes.
    """
    from fastapi import HTTPException

    limit = max_mb * 1024 * 1024
    path = directory / _upload_name(upload.filename)
    size = 0
    with path.open("wb") as out:
        while chunk := upload.file.read(_CHUNK_BYTES):
            size += len(chunk)
            if size > limit:
                raise HTTPException(status_code=413, detail=_too_large(max_mb))
            out.write(chunk)
    return path


@contextmanager
def _saved(upload: "UploadFile", max_mb: int) -> Iterator[Path]:
    """Copy an upload into a new temporary directory and yield its path.

    The directory and the file are deleted on exit, whatever happens.

    Raises:
        HTTPException: 413 once the upload passes ``max_mb`` megabytes.
    """
    with tempfile.TemporaryDirectory(prefix=_TEMP_PREFIX) as directory:
        yield _copy_upload(upload, Path(directory), max_mb)


def _dataset_id(dataset_id: str | None, upload: "UploadFile") -> str:
    """Return ``dataset_id``, or the uploaded file's stem as the CLI would use."""
    return dataset_id or default_dataset_id(PurePath(upload.filename or "").name)


def _load_dataset_id(dataset_id: str | None, upload: "UploadFile") -> str | None:
    """Return the dataset a load writes: as :func:`_dataset_id`, but None for RDF.

    An RDF file names its dataset, so None reads the file's only one.
    """
    if is_rdf_path(_upload_name(upload.filename)):
        return dataset_id or None
    return _dataset_id(dataset_id, upload)


def _configured_token(settings: Settings) -> str | None:
    """Return the API token, or None when it is unset or empty."""
    token = settings.api_token
    if token is None or not token.get_secret_value():
        return None
    return token.get_secret_value()


def _bearer_matches(token: str, authorization: str | None) -> bool:
    """Return whether an ``Authorization`` header sends ``token`` as its bearer token."""
    scheme, _, supplied = (authorization or "").partition(" ")
    # Starlette decodes header bytes as latin-1; encoding back gives the bytes
    # the client sent, so a non-ASCII token sent as UTF-8 matches.
    return scheme.lower() == "bearer" and secrets.compare_digest(
        supplied.strip().encode("latin-1"), token.encode()
    )


def _check_bearer(token: str, authorization: str | None) -> None:
    """Refuse a request that does not send ``token`` as its bearer token.

    Raises:
        HTTPException: 401 when the request sends no token or the wrong one.
    """
    from fastapi import HTTPException

    if not _bearer_matches(token, authorization):
        raise HTTPException(
            status_code=401, detail=WRONG_TOKEN, headers={"WWW-Authenticate": "Bearer"}
        )


def _route_path(scope: "Scope") -> str:
    """Return the request's path without the prefix the app is mounted under.

    This is the path the router matches. uvicorn and Starlette's ``Mount``
    put the prefix in ``root_path`` and keep it at the start of ``path``.
    """
    path: str = scope["path"]
    root_path: str = scope.get("root_path", "")
    if root_path and (path == root_path or path.startswith(root_path + "/")):
        return path[len(root_path) :]
    return path


def _access(path: str) -> Access:
    """Return what a request to ``path`` needs.

    ``/load``, ``/bootstrap`` and ``/jobs/...`` need write access, ``/health``
    nothing. Everything else needs read access: the read endpoints, the
    ``/docs``, ``/redoc`` and ``/openapi.json`` pages, and paths that do not
    exist, which then answer 404.
    """
    if path == "/health":
        return "open"
    if path.rstrip("/") in {"/load", "/bootstrap", "/jobs"} or path.startswith("/jobs/"):
        return "write"
    return "read"


def _declared_size(headers: "Headers") -> int | None:
    """Return the request's ``Content-Length``, or None when it sends none or a bad one."""
    try:
        return int(headers["content-length"])
    except (KeyError, ValueError):
        return None


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(moment: datetime | None) -> str | None:
    return moment.isoformat() if moment is not None else None


def _remove(directory: Path | None) -> None:
    if directory is not None:
        shutil.rmtree(directory, ignore_errors=True)


@dataclasses.dataclass
class Job:
    """One ``/load`` or ``/bootstrap`` request, waiting for or run by the worker.

    Attributes:
        id: The id ``/jobs/{job_id}`` takes.
        kind: ``"load"`` or ``"bootstrap"``.
        run: The blocking call that does the work; it returns the job's result.
        directory: A temporary directory the job owns, such as the one that
            holds its upload. It is deleted when the job ends.
        status: ``queued``, ``running``, ``succeeded`` or ``failed``.
        created_at: When the request arrived.
        started_at: When the worker started the job.
        finished_at: When the job ended.
        result: What ``run`` returned, once the job has succeeded.
        error: Why the job failed.
    """

    id: str
    kind: str
    run: Callable[[], dict[str, Any]] = dataclasses.field(repr=False)
    directory: Path | None = None
    status: JobStatus = "queued"
    created_at: datetime = dataclasses.field(default_factory=_now)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return the job as ``/jobs/{job_id}`` reports it."""
        return {
            "job_id": self.id,
            "kind": self.kind,
            "status": self.status,
            "created_at": _iso(self.created_at),
            "started_at": _iso(self.started_at),
            "finished_at": _iso(self.finished_at),
            "result": self.result,
            "error": self.error,
        }


class JobQueue:
    """Run jobs one at a time, in the order they arrive, off the event loop.

    :meth:`start` and :meth:`stop` run in the application's lifespan, on the
    event loop the requests use.
    """

    def __init__(self, max_jobs: int = MAX_JOBS, max_pending: int = MAX_PENDING_JOBS) -> None:
        self.max_jobs = max_jobs
        self.max_pending = max_pending
        self._jobs: dict[str, Job] = {}
        self._queue: asyncio.Queue[Job] | None = None
        self._worker: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Start the worker."""
        queue: asyncio.Queue[Job] = asyncio.Queue()
        self._queue = queue
        self._worker = asyncio.create_task(self._work(queue))

    async def stop(self) -> None:
        """Stop the worker, fail the jobs it did not finish, and delete their files.

        A load that is running carries on in its thread until it returns;
        Python cannot stop a thread.
        """
        if self._worker is not None:
            self._worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._worker
        self._worker = self._queue = None
        for job in self._jobs.values():
            if job.finished_at is None:
                job.status, job.error, job.finished_at = "failed", STOPPED_ERROR, _now()
                _remove(job.directory)

    def submit(
        self, kind: str, run: Callable[[], dict[str, Any]], directory: Path | None = None
    ) -> Job:
        """Queue a job and return it.

        Args:
            kind: ``"load"`` or ``"bootstrap"``.
            run: The blocking call that does the work.
            directory: A temporary directory the job owns and deletes when it ends.

        Returns:
            The new job, with status ``queued``.

        Raises:
            RuntimeError: If the worker is not running: the application's
                lifespan did not start.
        """
        if self._queue is None:
            raise RuntimeError(
                "The job worker is not running. Serve the app with its lifespan, as uvicorn "
                "does; with fastapi.testclient, use TestClient(app) as a context manager."
            )
        job = Job(id=uuid.uuid4().hex, kind=kind, run=run, directory=directory)
        self._jobs[job.id] = job
        self._queue.put_nowait(job)
        return job

    def is_full(self) -> bool:
        """Return whether ``max_pending`` jobs are waiting or running."""
        pending = sum(1 for job in self._jobs.values() if job.finished_at is None)
        return pending >= self.max_pending

    def get(self, job_id: str) -> Job | None:
        """Return the job with this id, or None if there is none or it was forgotten."""
        return self._jobs.get(job_id)

    async def _work(self, queue: asyncio.Queue[Job]) -> None:
        while True:
            job = await queue.get()
            await self._run(job)

    async def _run(self, job: Job) -> None:
        job.status, job.started_at = "running", _now()
        try:
            job.result = await asyncio.to_thread(job.run)
            job.status = "succeeded"
        except asyncio.CancelledError:
            job.status, job.error = "failed", STOPPED_ERROR
            raise
        except CLIENT_ERRORS as exc:
            job.status, job.error = "failed", str(exc)
        except Exception:
            logger.exception("Job failed", extra={"job_id": job.id, "kind": job.kind})
            job.status, job.error = "failed", UNEXPECTED_ERROR
        finally:
            job.finished_at = _now()
            _remove(job.directory)
        logger.info(
            "Job finished",
            extra={"job_id": job.id, "kind": job.kind, "status": job.status},
        )
        self._forget_old_jobs()

    def _forget_old_jobs(self) -> None:
        finished = [job_id for job_id, job in self._jobs.items() if job.finished_at is not None]
        for job_id in finished[: max(0, len(finished) - self.max_jobs)]:
            del self._jobs[job_id]


class RateLimiter:
    """A token bucket per client, refilled at ``per_minute`` requests a minute.

    A client that has been quiet can send up to ``per_minute`` requests at
    once; after that, one more each ``60 / per_minute`` seconds. Zero turns
    the limit off. Every call runs on the event loop, so there is no lock.
    """

    def __init__(self, per_minute: int, clock: Callable[[], float] = time.monotonic) -> None:
        self.per_minute = per_minute
        self._clock = clock
        self._buckets: dict[str, tuple[float, float]] = {}

    def take(self, client: str) -> float:
        """Take one request from the client's bucket.

        Args:
            client: The client's address.

        Returns:
            0 when the request may go ahead, otherwise the seconds until it could.
        """
        if self.per_minute <= 0:
            return 0.0
        now = self._clock()
        if len(self._buckets) >= MAX_TRACKED_CLIENTS:
            self._forget_full_buckets(now)
        tokens, last = self._buckets.get(client, (float(self.per_minute), now))
        tokens = self._refilled(tokens, now - last)
        # Rounding in ``now - last`` can leave a client that waited exactly
        # its Retry-After a hair short of a whole request; let it through.
        if tokens >= 1 - _ROUNDING_SLACK:
            self._buckets[client] = (tokens - 1, now)
            return 0.0
        self._buckets[client] = (tokens, now)
        return (1 - tokens) * 60 / self.per_minute

    def _refilled(self, tokens: float, elapsed: float) -> float:
        return min(float(self.per_minute), tokens + elapsed * self.per_minute / 60)

    def _forget_full_buckets(self, now: float) -> None:
        # A full bucket is the same as no bucket, so dropping it changes nothing.
        for client, (tokens, last) in list(self._buckets.items()):
            if self._refilled(tokens, now - last) >= self.per_minute:
                del self._buckets[client]


class _APIGate:
    """ASGI middleware that refuses a request from its headers, before reading its body.

    FastAPI reads an upload before it runs an endpoint's dependencies, so a
    check made there comes after the whole file is on disk. This middleware
    checks, in order:

    1. the rate limit (429 with ``Retry-After``);
    2. the bearer token (401), or 403 on a write endpoint while no token is set;
    3. a ``Content-Length`` past the upload limit (413).

    A body sent without a ``Content-Length`` is cut off with 413 once it
    passes the limit. ``/health`` goes through untouched.
    """

    def __init__(self, app: "ASGIApp", *, settings: Settings, limiter: RateLimiter) -> None:
        self.app = app
        self.settings = settings
        self.limiter = limiter
        self.max_body = settings.api_max_upload_mb * 1024 * 1024 + FORM_OVERHEAD_BYTES

    async def __call__(self, scope: "Scope", receive: "Receive", send: "Send") -> None:
        """Answer a refused request, or pass it on with its body size capped."""
        access = _access(_route_path(scope)) if scope["type"] == "http" else "open"
        if access == "open":
            await self.app(scope, receive, send)
            return
        refusal = self._refusal(scope, access)
        if refusal is not None:
            await refusal(scope, receive, send)
            return
        await self.app(scope, self._capped(receive), send)

    def _refusal(self, scope: "Scope", access: Access) -> "JSONResponse | None":
        """Return the answer to a request refused on its headers, or None."""
        from fastapi.responses import JSONResponse
        from starlette.datastructures import Headers

        client = scope.get("client")
        wait = self.limiter.take(client[0] if client else "unknown")
        if wait > 0:
            seconds = math.ceil(wait)
            detail = (
                f"Rate limit reached ({self.limiter.per_minute} requests a minute per client). "
                f"Try again in {seconds} s."
            )
            return JSONResponse(
                {"detail": detail}, status_code=429, headers={"Retry-After": str(seconds)}
            )
        headers = Headers(scope=scope)
        token = _configured_token(self.settings)
        if access == "write" and token is None:
            return JSONResponse({"detail": WRITES_OFF}, status_code=403)
        needs_token = access == "write" or not self.settings.api_public_reads
        if token is not None and needs_token:
            if not _bearer_matches(token, headers.get("authorization")):
                return JSONResponse(
                    {"detail": WRONG_TOKEN},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
        size = _declared_size(headers)
        if size is not None and size > self.max_body:
            return JSONResponse(
                {"detail": _too_large(self.settings.api_max_upload_mb)}, status_code=413
            )
        return None

    def _capped(self, receive: "Receive") -> "Receive":
        """Wrap ``receive`` so it raises 413 once the body passes the limit."""
        from fastapi import HTTPException

        received = 0

        async def capped() -> "Message":
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_body:
                # FastAPI passes an HTTPException raised while it reads the
                # body on to its handler, which answers with it.
                raise HTTPException(
                    status_code=413, detail=_too_large(self.settings.api_max_upload_mb)
                )
            return message

        return capped


async def _neo4j_status(settings: Settings) -> str:
    """Return ``"ok"`` if Neo4j answers with these settings, else ``"unreachable"``."""
    try:
        kwargs = {**driver_kwargs(settings), "connection_timeout": HEALTH_TIMEOUT_S}
        driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
            **kwargs,
        )
        try:
            async with asyncio.timeout(HEALTH_TIMEOUT_S):
                await driver.verify_connectivity()
        finally:
            await driver.close()
    # Health must answer, whatever went wrong: bad TLS settings, a refused
    # connection, wrong credentials or a timeout all mean "not usable".
    except Exception as exc:  # noqa: BLE001 - any failure means unreachable
        logger.debug("Neo4j health check failed", extra={"error": repr(exc)})
        return "unreachable"
    return "ok"


async def _bad_request(request: "Request", exc: Exception) -> "JSONResponse":
    """Answer a ddigraph input error with 400 and its message, no traceback."""
    from fastapi.responses import JSONResponse

    return JSONResponse(status_code=400, content={"detail": str(exc)})


def create_app(settings: Settings | None = None) -> "FastAPI":  # noqa: C901 - known debt, see the quality page
    """Build the FastAPI application.

    The job worker starts and stops with the application's lifespan, which
    uvicorn runs. With ``fastapi.testclient``, use ``TestClient(app)`` as a
    context manager, or ``/load`` and ``/bootstrap`` cannot queue jobs.

    Args:
        settings: Connection, token, rate-limit and upload-limit settings.
            Defaults to ``Settings()``, read from the environment.

    Returns:
        The application, ready for uvicorn or ``fastapi.testclient``.

    Raises:
        ImportError: If the ``api`` extra is not installed.
    """
    try:
        # FastAPI needs python-multipart for the uploads, and raises RuntimeError without it.
        import python_multipart  # noqa: F401
        from fastapi import (
            Depends,
            FastAPI,
            File,
            Header,
            HTTPException,
            Request,
            Response,
            UploadFile,
        )
    except ImportError as exc:
        raise ImportError(
            "The HTTP API needs FastAPI and python-multipart, which are optional. "
            'Install them with: pip install "ddigraph[api]"'
        ) from exc

    settings = settings or Settings()
    max_mb = settings.api_max_upload_mb
    upload_file = Annotated[UploadFile, File(description="The DDI or RDF file")]
    authorization_header = Annotated[str | None, Header()]
    jobs = JobQueue(max_pending=MAX_PENDING_JOBS)
    limiter = RateLimiter(settings.api_rate_limit)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await jobs.start()
        try:
            yield
        finally:
            await jobs.stop()

    # _APIGate checks the token before the body is read. These dependencies
    # check it again at the route, so the rule holds however the app is
    # mounted, and they put the Authorization header in the OpenAPI page.
    async def read_access(authorization: authorization_header = None) -> None:
        """Ask for the token on a read endpoint when one is set and reads are not public."""
        token = _configured_token(settings)
        if token is not None and not settings.api_public_reads:
            _check_bearer(token, authorization)

    async def write_access(authorization: authorization_header = None) -> None:
        """Ask for the token on a write endpoint; answer 403 when none is set."""
        token = _configured_token(settings)
        if token is None:
            raise HTTPException(status_code=403, detail=WRITES_OFF)
        _check_bearer(token, authorization)

    reads = [Depends(read_access)]
    writes = [Depends(write_access)]

    def refuse_when_full() -> None:
        if jobs.is_full():
            raise HTTPException(
                status_code=503,
                detail=(
                    f"The job queue is full ({jobs.max_pending} jobs are waiting or running). "
                    f"Try again in {QUEUE_FULL_RETRY_AFTER} s."
                ),
                headers={"Retry-After": str(QUEUE_FULL_RETRY_AFTER)},
            )

    def accepted(job: Job, request: Request, response: Response) -> dict[str, str]:
        response.headers["Location"] = str(request.url_for("get_job", job_id=job.id))
        return {"job_id": job.id, "status": job.status}

    app = FastAPI(title="ddigraph", version=ddigraph.__version__, lifespan=lifespan)
    app.state.jobs = jobs
    app.add_middleware(_APIGate, settings=settings, limiter=limiter)
    for error in CLIENT_ERRORS:
        app.add_exception_handler(error, _bad_request)

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Report the ddigraph version and whether Neo4j answers."""
        return {
            "status": "ok",
            "version": ddigraph.__version__,
            "neo4j": await _neo4j_status(settings),
        }

    @app.post("/detect", dependencies=reads)
    def detect(file: upload_file) -> dict[str, str]:
        """Return the DDI flavor of the file."""
        with _saved(file, max_mb) as path:
            return {"format": ddigraph.detect(path, huge_tree=settings.xml_huge_tree)}

    @app.post("/preview", dependencies=reads)
    def preview(
        file: upload_file,
        format: str = "text",
        limit: int = 0,
        flavor: str | None = None,
        dataset_id: str | None = None,
    ) -> Response:
        """Summarise the file's graph shape as text, Mermaid or HTML."""
        with _saved(file, max_mb) as path:
            rendered = ddigraph.preview(
                path,
                format=format,
                limit=limit,
                flavor=flavor,
                dataset_id=_dataset_id(dataset_id, file),
                chunk_size=settings.chunk_size,
                huge_tree=settings.xml_huge_tree,
                memory_limit=settings.memory_limit_mb * 2**20,
                engine=settings.engine,
            )
        return Response(content=rendered, media_type=PREVIEW_MEDIA_TYPES[format])

    @app.post("/validate", dependencies=reads)
    def validate_file(
        file: upload_file, flavor: str | None = None, max_issues: int = 20
    ) -> dict[str, Any]:
        """Validate DDI XML against its official XSD. Answers 200 when invalid too."""
        with _saved(file, max_mb) as path:
            try:
                result = validate(
                    path, flavor=flavor, max_issues=max_issues, huge_tree=settings.xml_huge_tree
                )
            except OSError as exc:
                # lxml reports bytes that do not match the declared encoding
                # as an OSError when it reads the file itself.
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "valid": result.valid,
            "flavor": result.flavor,
            "version": result.version,
            "schema": result.schema.name,
            "issues": [dataclasses.asdict(issue) for issue in result.issues],
        }

    @app.post("/export", dependencies=reads)
    def export(
        file: upload_file,
        format: str = "turtle",
        flavor: str | None = None,
        dataset_id: str | None = None,
    ) -> Response:
        """Return the file's graph as RDF or JSON."""
        if format in DIRECTORY_FORMATS:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{format} writes a directory of files; use the ddigraph export command for it"
                ),
            )
        with _saved(file, max_mb) as path:
            result = ddigraph.export(
                path,
                path.with_name("export" + EXTENSIONS.get(format, "")),
                format=format,
                flavor=flavor,
                dataset_id=_dataset_id(dataset_id, file),
                chunk_size=settings.chunk_size,
                huge_tree=settings.xml_huge_tree,
                memory_limit=settings.memory_limit_mb * 2**20,
                engine=settings.engine,
            )
            content = result.path.read_bytes()
        return Response(content=content, media_type=EXPORT_MEDIA_TYPES[format])

    @app.post("/load", status_code=202, dependencies=writes)
    async def load(
        request: Request,
        response: Response,
        file: upload_file,
        dataset_id: str | None = None,
        replace: bool = False,
        dry_run: bool = False,
        resolve: Literal["exact", "latest-declared", "fail"] = "exact",
    ) -> dict[str, str]:
        """Queue a job that loads the file into Neo4j. Needs the bearer token."""
        refuse_when_full()
        load_dataset_id = _load_dataset_id(dataset_id, file)
        # The job owns this directory and deletes it when it ends.
        directory = Path(tempfile.mkdtemp(prefix=_TEMP_PREFIX))
        try:
            path = await asyncio.to_thread(_copy_upload, file, directory, max_mb)

            def run() -> dict[str, Any]:
                result = ddigraph.load(
                    path,
                    dataset_id=load_dataset_id,
                    replace=replace,
                    dry_run=dry_run,
                    resolve=resolve,
                    settings=settings,
                )
                return msgspec.to_builtins(result)  # type: ignore[no-any-return]

            job = jobs.submit("load", run, directory)
        except BaseException:
            _remove(directory)
            raise
        return accepted(job, request, response)

    @app.post("/bootstrap", status_code=202, dependencies=writes)
    async def bootstrap(
        request: Request,
        response: Response,
        drop_legacy: bool = False,
        dry_run: bool = False,
    ) -> dict[str, str]:
        """Queue a job that creates the key constraint and indexes. Needs the bearer token."""
        refuse_when_full()

        def run() -> dict[str, Any]:
            statements = ddigraph.bootstrap(
                drop_legacy=drop_legacy, dry_run=dry_run, settings=settings
            )
            return {"drop_legacy": drop_legacy, "dry_run": dry_run, "statements": statements}

        return accepted(jobs.submit("bootstrap", run), request, response)

    @app.get("/jobs/{job_id}", dependencies=writes)
    async def get_job(job_id: str) -> dict[str, Any]:
        """Report a job's status, timestamps, and result or error. Needs the bearer token."""
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"No job {job_id!r}. The server keeps the last {MAX_JOBS} finished jobs "
                    "until it restarts."
                ),
            )
        return job.to_dict()

    return app


def run(settings: Settings, *, host: str, port: int) -> None:
    """Serve the HTTP API with uvicorn until interrupted.

    uvicorn ignores ``X-Forwarded-For`` here, so the rate limit counts each
    connecting address. Behind a proxy, every client then shares the proxy's
    limit; run uvicorn yourself with ``--proxy-headers`` and
    ``--forwarded-allow-ips`` to count them apart.

    Args:
        settings: Passed to :func:`create_app`.
        host: Interface to bind.
        port: Port to bind.

    Raises:
        ImportError: If the ``api`` extra is not installed.
    """
    try:
        import uvicorn
    except ImportError as exc:
        raise ImportError(
            "The HTTP API needs uvicorn, which is optional. "
            'Install it with: pip install "ddigraph[api]"'
        ) from exc

    # uvicorn trusts X-Forwarded-For from 127.0.0.1 by default, which would let
    # any local client pick the address the rate limit counts against.
    uvicorn.run(create_app(settings), host=host, port=port, proxy_headers=False)


__all__ = ["Job", "JobQueue", "RateLimiter", "create_app", "run"]
