# the pipeline: airflow and dbt. paths are relative to the repo root, the build context
# three stages:
# - venvs: airflow and dbt, each in its own venv. only their requirements files, so a change to a model or a dag does
#   not rebuild it
# - runtime: venvs plus the projects and the dbt packages. prod runs it, dev mounts the repo on top
# - dev: venvs plus the apps' venvs, the dev tools and psql. the dev container only

# the same base as the other images
FROM python:3.14-slim AS venvs

# git: the dev container's, and dbt deps for a package from a git url
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# one venv each: airflow's constraints would otherwise force their versions on dbt
COPY docker/pipeline/requirements-airflow.txt /tmp/requirements/airflow.txt
COPY docker/pipeline/requirements-dbt.txt /tmp/requirements/dbt.txt
RUN for venv in airflow dbt; do \
        python -m venv /opt/venvs/$venv \
        && /opt/venvs/$venv/bin/pip install --no-cache-dir -r /tmp/requirements/$venv.txt || exit 1; \
    done \
    && rm -rf /tmp/requirements

# airflow and dbt from any folder, each with the python of its own venv
ENV PATH=/opt/venvs/airflow/bin:/opt/venvs/dbt/bin:$PATH \
    AIRFLOW_HOME=/opt/airflow \
    DBT_PROJECT_DIR=/usr/app/data_build_tool \
    DBT_PROFILES_DIR=/usr/app/data_build_tool \
    PYTHONUNBUFFERED=1

FROM venvs AS runtime

# at the paths the repo is mounted at in dev, so the mount hides them
COPY data_build_tool/ /usr/app/data_build_tool/
COPY airflow/ /usr/app/airflow/

# - dbt parse checks the project, so a release that does not parse never becomes an image. it connects to nothing,
#   but the profile needs every env var: placeholders, for this command only
RUN dbt deps \
    && DBT_HOST=build DBT_PORT=0 DBT_DBNAME=build DBT_USER=build DBT_ENV_SECRET_PASSWORD=build TZ=Europe/Amsterdam \
        dbt parse

WORKDIR /usr/app

# compose gives the component, such as "scheduler" or "api-server"
ENTRYPOINT ["airflow"]

# dev: the dev container, from venvs, so airflow and dbt are runtime's exact build
# - not from runtime: the repo mount hides its projects, and a change to a model would rebuild this stage
# - node, Claude Code and pwsh come from the features of .devcontainer/dev/devcontainer.json
FROM venvs AS dev

# - libatomic1: node needs it, and the slim image lacks it
# - curl and ca-certificates: to fetch the signing key of postgresql's package source, below
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# psql, pg_dump and pg_restore at the server's major version, from postgresql's package source: debian has only 17
# - change together with the postgres image tag in docker/compose.yaml
RUN install -d /usr/share/postgresql-common/pgdg \
    && curl --fail -sSo /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && . /etc/os-release \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt $VERSION_CODENAME-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
    && rm -rf /var/lib/apt/lists/*

# one venv per app, from its own requirements file, and one for the dev tools
# - pytest goes into each venv whose code it tests, so it can import that code: the web apps, and the dags' utils
# - airflow's constraints pin none of pytest's own libraries, and it moves none of their pins
COPY docker/webapps/requirements-webapps.txt /tmp/requirements/webapps.txt
COPY docker/pipeline/requirements-tools.txt /tmp/requirements/tools.txt
COPY docker/pipeline/requirements-pytest.txt /tmp/requirements/pytest.txt
RUN for venv in webapps tools; do \
        python -m venv /opt/venvs/$venv \
        && /opt/venvs/$venv/bin/pip install --no-cache-dir -r /tmp/requirements/$venv.txt || exit 1; \
    done \
    && for venv in webapps airflow; do \
        /opt/venvs/$venv/bin/pip install --no-cache-dir -r /tmp/requirements/pytest.txt || exit 1; \
    done \
    && rm -rf /tmp/requirements

# webapps first, so "python" and "pytest" are the web apps'. each tool still runs with its own venv's python
ENV PATH=/opt/venvs/webapps/bin:/opt/venvs/tools/bin:$PATH

# - LANG: the slim image sets no locale, so psql, perl and less would fall back to ascii
# - PYTHONPATH: the packages in python/src run without being installed
# - no __pycache__ in the mounted repo
ENV LANG=C.UTF-8 \
    PYTHONPATH=/usr/app/python/src \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/app

# nothing to run: the container stays up while the dev container is open
CMD ["sleep", "infinity"]
