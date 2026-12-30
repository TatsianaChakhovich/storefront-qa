# Storefront QA

[![CI](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/ci.yml/badge.svg)](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/ci.yml)
[![Deploy](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/deploy.yml/badge.svg)](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/deploy.yml)
[![Containers](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/containers.yml/badge.svg)](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/containers.yml)
[![Monitor](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/monitor.yml/badge.svg)](https://github.com/TatsianaChakhovich/storefront-qa/actions/workflows/monitor.yml)

I built this project to show how I write automated tests and how I plug them into a CI/CD pipeline.

It's a small online store running on AWS, with 176 tests in Python and Playwright, Terraform for the infrastructure, Docker and Kubernetes for running the tests in containers, and GitHub Actions that test every change, deploy only when the tests pass, and then test the live site again.

Live demo: https://vxhavqp1nb.execute-api.us-west-2.amazonaws.com/

## The app

The store has five pages: catalog, product details, cart, checkout and order confirmation. You can browse products, add them to a cart, change quantities, apply a discount code and place an order.

A few rules give the tests something to work with. Shipping is free from \$50, otherwise \$5. The code SAVE10 takes 10% off orders of \$50 or more. You can buy up to 10 of an item, and never more than what's in stock. I set the prices so carts land right on the edge: Yoga Mat plus Jump Rope is \$49.99, and two Foam Rollers are exactly \$50.00.

On AWS, the API is a Python Lambda function behind API Gateway, with data in DynamoDB. The pages are meant to be served from S3 through CloudFront; new AWS accounts need AWS Support to verify them before they can create CloudFront, so until then the same Lambda also serves the pages (`enable_cloudfront = false` in Terraform). The same Lambda code can also run locally with an in-memory store, which is how CI runs the full test suite before anything gets deployed.

```mermaid
flowchart LR
    U[Browser] --> CF[CloudFront] --> S3[(S3)]
    U -->|/api| APIGW[API Gateway] --> L[Lambda] --> DDB[(DynamoDB)]
```

## Tests

| Layer | Tests | Tools | What they cover |
|---|---|---|---|
| Unit | 56 | pytest, moto | Pricing and discount rules, API routing, DynamoDB code |
| API | 63 | pytest, requests | Every endpoint, cart and checkout flows, bad input, concurrent checkouts |
| UI | 57 | pytest, Playwright | Customer journeys across all five pages, mobile, error handling |

The UI tests use the Page Object Model. Each page has its own class, and a method that takes you to another page returns that page, so a test reads the way a customer shops:

```python
confirmation = (
    catalog.open_product("Yoga Mat")
    .add_to_cart(quantity=1)
    .view_cart()
    .proceed_to_checkout()
    .place_order("qa@example.com")
)
expect(confirmation.totals.total).to_have_text("$34.99")
```

Page objects only find elements and click things. The assertions stay in the tests, so when something fails the report says what was expected and what actually showed up. For tests that don't care about the shopping steps, a fixture builds the cart through the API and opens the page directly.

I spent a lot of time on the unhappy paths: quantities of -1, 0 and 11, invalid emails, wrong or lowercase discount codes, links to products that don't exist, the API going down, a server error at checkout, a slow response, and double-clicking "Place order".

Two of those tests found real bugs. A test that fires several checkouts for the same cart at once created duplicate orders about one time in twenty. I fixed it by versioning the cart so an order only goes through if the cart hasn't changed, and it's been clean in 50 runs since. The other one was the "Proceed to checkout" button showing on an empty cart because a CSS rule overrode the `hidden` attribute.

## Performance

`tests/performance/locustfile.py` is a load test written with Locust. Each simulated shopper browses products, fills a cart and sometimes buys, and the test also checks that the order total is right, not only that the answer was fast.

    pip install -r requirements-perf.txt
    python app/local_server.py        # in another terminal
    locust -f tests/performance/locustfile.py --headless --users 20 --spawn-rate 5 --run-time 30s

The run fails if more than 1% of requests fail or if the 95th percentile is over 500 ms. It only runs against a local address, never the live site.

It found a real problem. With 200 users, the local server dropped about 0.3% of requests with "connection reset", and the slowest took around 2 seconds. The server let only 5 new connections wait at a time. After raising that to 128, the same test had no failures and the slowest request took about 35 ms. This was the local test server, not AWS Lambda.

## CI/CD

There are five workflows in `.github/workflows`.

`ci.yml` runs on every pull request. It lints the code with ruff, runs the unit tests, and checks that the Terraform files are valid. If those pass, it starts the app inside the CI runner and runs the API and UI tests against it. Failed UI tests leave a Playwright trace and a screenshot in the run's artifacts, so I can see what the browser saw.

`deploy.yml` runs when something is merged to `main`. It runs all of `ci.yml` first, and only if that passes does it run `terraform apply` to update AWS. Then it waits for the site to come up and runs the same API and UI tests against the real URLs. The tests don't change between local and AWS; only the `API_URL` and `WEB_URL` environment variables do. There are no AWS keys stored in GitHub: the job signs in with OIDC, using a role that only trusts this repo's `main` branch.

`monitor.yml` runs the smoke tests against the live site every 6 hours. If they fail, GitHub emails me.

```mermaid
flowchart LR
    PR[Pull request] --> CI[ci.yml: lint, unit, API, UI]
    CI -->|merge| D[deploy.yml: test, deploy, test live]
    D --> M[monitor.yml: every 6 hours]
```

`containers.yml` runs on every pull request too. It builds a Docker image for the app and one for the tests, then runs the full API and UI suite twice: once with Docker Compose, and once inside a Kubernetes cluster that it creates in the runner. More on that below.

`performance.yml` runs the load test on every pull request, against the app inside the CI runner, and saves an HTML report.

On the AWS side, CloudWatch alarms email me about Lambda errors, 5xx responses, slow responses (p95 over 1 second) and throttling, and there's a dashboard for traffic and latency.

## Running it

You need Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
playwright install chromium
python app/local_server.py        # http://localhost:8000
```

Then, in another terminal:

```bash
pytest                            # all tests
pytest -m ui --headed             # watch the browser
```

To deploy to your own AWS account, run the one-time setup in `infra/bootstrap` (it creates the Terraform state bucket and the role GitHub deploys with):

```bash
cd infra/bootstrap
terraform init
terraform apply -var="github_repo=TatsianaChakhovich/storefront-qa"
```

Then add `AWS_ROLE_ARN`, `TF_STATE_BUCKET` and `AWS_REGION` as repository variables in GitHub and push to `main`. Everything is pay-per-use, so it costs a few cents a month at most.

## Docker and Kubernetes

The app and the tests each have their own image in `docker/`:

- `app.Dockerfile` runs the store on `python:3.12-slim` as a non-root user, with a health check on `/api/health`.
- `tests.Dockerfile` starts from Microsoft's Playwright image, so Chromium and its system libraries are already there, and runs `pytest`.

With Docker installed, one command builds both, starts the store, waits for its health check, and runs every API and UI test:

```bash
docker compose up --build --exit-code-from tests
```

The exit code is the tests' exit code, and the reports land in `reports/`. To run something else, pass pytest arguments, for example `docker compose run tests -m smoke`.

In CI, the `kubernetes` job in `containers.yml` goes one step further. It creates a cluster with [kind](https://kind.sigs.k8s.io/), loads both images, and applies the files in `k8s/`:

| File | What it does |
|---|---|
| `namespace.yaml` | Keeps everything in a `storefront` namespace |
| `app.yaml` | A Deployment and a Service. Readiness and liveness probes on `/api/health`, CPU and memory limits, non-root and a read-only file system |
| `tests-job.yaml` | A Job that runs the suite once against `http://storefront:8000`, with no retries, so a failure is never hidden |

The workflow waits for the rollout, runs the Job, fails the build if the Job fails, and saves the test log, app log and cluster events as artifacts.

```mermaid
flowchart LR
    B[Build images] --> K[kind cluster]
    K --> D[Deployment + Service]
    D -->|ready| J[Test Job]
    J --> R[Logs and reports]
```

The Deployment runs one replica on purpose. The local build keeps carts in memory, so two pods would each have their own carts and tests would fail at random. On AWS the data is in DynamoDB, which is what would let the app scale out.

## Layout

```
app/                  the store: Lambda backend, five HTML pages, local server
tests/unit/           business rules and DynamoDB code
tests/api/            HTTP tests
tests/ui/             Playwright tests; pages/ holds the page objects
tests/support/        API client and test data
docker/               Dockerfiles for the app and the test runner
k8s/                  Kubernetes namespace, app Deployment and Service, test Job
infra/                Terraform
.github/workflows/    ci.yml, deploy.yml, containers.yml, monitor.yml
```

Next on my list: load tests with k6, accessibility checks with axe-core, and a staging environment with a manual approval step.
