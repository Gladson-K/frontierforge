# Docker pipelines

Each V2 use case has its own small image. Plain Docker commands are the supported
baseline; Docker Compose is optional and not required. Build and run from the
repository root.

| Image | Command |
| --- | --- |
| `frontierforge:quantum` | `docker build -f docker/Dockerfile.quantum -t frontierforge:quantum . && docker run --rm frontierforge:quantum` |
| `frontierforge:neuro` | `docker build -f docker/Dockerfile.neuro -t frontierforge:neuro . && docker run --rm frontierforge:neuro` |
| `frontierforge:bayes` | `docker build -f docker/Dockerfile.bayes -t frontierforge:bayes . && docker run --rm frontierforge:bayes` |
| `frontierforge:photonic` | `docker build -f docker/Dockerfile.photonic -t frontierforge:photonic . && docker run --rm frontierforge:photonic` |
| `frontierforge:cellular` | `docker build -f docker/Dockerfile.cellular -t frontierforge:cellular . && docker run --rm frontierforge:cellular` |
| `frontierforge:reversible` | `docker build -f docker/Dockerfile.reversible -t frontierforge:reversible . && docker run --rm frontierforge:reversible` |
| `frontierforge:reservoir` | `docker build -f docker/Dockerfile.reservoir -t frontierforge:reservoir . && docker run --rm frontierforge:reservoir` |
| `frontierforge:tests` | `docker build -f docker/Dockerfile.tests -t frontierforge:tests . && docker run --rm frontierforge:tests` |
| `frontierforge:gui` | `docker build -f gui/Dockerfile -t frontierforge:gui . && docker run --rm -p 127.0.0.1:18112:18112 --read-only --tmpfs /tmp frontierforge:gui` |
| `frontierforge-gui-backend-test` | `docker build -f gui/Dockerfile.test -t frontierforge-gui-backend-test . && docker run --rm frontierforge-gui-backend-test` |
| `frontierforge-gui-frontend-test` | `docker build -f gui/Dockerfile.frontend-test -t frontierforge-gui-frontend-test . && docker run --rm frontierforge-gui-frontend-test` |

Run every image with `./docker/run_all.sh`. All images are based on
`python:3.12-slim`, install no third-party packages, and execute a fixed seeded
demo so output is reproducible. Full local and Docker logs are recorded in
`docs/TEST-RESULTS.md`.

Docker is a verification environment only; results remain CPU simulations and
are not evidence of quantum, photonic, or energy advantage.
