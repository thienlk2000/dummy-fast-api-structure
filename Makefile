# Makefile for FastAPI Blog Application

# Variables
PYTHON := python3
PIP := pip3
PROJECT_NAME := fastapi_blog_app
VENV := venv
TEST_PATH := tests/
SRC_PATH := src/

# Colors for terminal output
RED := \033[31m
GREEN := \033[32m
YELLOW := \033[33m
BLUE := \033[34m
NC := \033[0m  # No Color

.PHONY: help install install-dev setup clean test test-unit test-integration test-coverage test-fast lint format security check-all run run-dev docker-build docker-run docker-compose-up docker-compose-down migration migration-create migration-upgrade migration-downgrade

# Default target
.DEFAULT_GOAL := help

## Help
help: ## Show this help message
	@echo "$(BLUE)FastAPI Blog Application Commands$(NC)"
	@echo "=================================="
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make $(GREEN)<target>$(NC)\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  $(GREEN)%-20s$(NC) %s\n", $$1, $$2 } /^##@/ { printf "\n$(BLUE)%s$(NC)\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

##@ Environment Setup
install: ## Install production dependencies
	@echo "$(BLUE)Installing production dependencies...$(NC)"
	$(PIP) install -r requirements.txt

install-dev: ## Install development dependencies
	@echo "$(BLUE)Installing development dependencies...$(NC)"
	$(PIP) install -r requirements.txt
	$(PIP) install pytest-cov pytest-html pytest-xdist pre-commit black isort flake8 mypy bandit safety

setup: ## Setup development environment
	@echo "$(BLUE)Setting up development environment...$(NC)"
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --upgrade pip
	$(VENV)/bin/pip install -r requirements.txt
	$(VENV)/bin/pre-commit install
	@echo "$(GREEN)Development environment setup complete!$(NC)"
	@echo "$(YELLOW)Activate with: source $(VENV)/bin/activate$(NC)"

clean: ## Clean up temporary files and caches
	@echo "$(BLUE)Cleaning up...$(NC)"
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf build/ dist/ .coverage htmlcov/ .pytest_cache/ .mypy_cache/
	rm -rf test.db* chroma/ data/
	@echo "$(GREEN)Cleanup complete!$(NC)"

##@ Testing
test: ## Run all tests
	@echo "$(BLUE)Running all tests...$(NC)"
	$(PYTHON) -m pytest $(TEST_PATH) -v --tb=short

test-unit: ## Run unit tests only
	@echo "$(BLUE)Running unit tests...$(NC)"
	$(PYTHON) -m pytest tests/unit/ -v --tb=short

test-integration: ## Run integration tests only
	@echo "$(BLUE)Running integration tests...$(NC)"
	$(PYTHON) -m pytest tests/integration/ -v --tb=short

test-coverage: ## Run tests with coverage report
	@echo "$(BLUE)Running tests with coverage...$(NC)"
	$(PYTHON) -m pytest $(TEST_PATH) --cov=$(SRC_PATH) --cov-report=html --cov-report=term-missing --cov-report=xml

test-fast: ## Run fast tests (exclude slow markers)
	@echo "$(BLUE)Running fast tests...$(NC)"
	$(PYTHON) -m pytest -m "not slow" -v

test-parallel: ## Run tests in parallel
	@echo "$(BLUE)Running tests in parallel...$(NC)"
	$(PYTHON) -m pytest $(TEST_PATH) -n auto -v

test-specific: ## Run specific test module (usage: make test-specific MODULE=auth)
	@echo "$(BLUE)Running tests for module: $(MODULE)$(NC)"
	$(PYTHON) -m pytest tests/unit/test_$(MODULE).py -v

test-watch: ## Run tests in watch mode
	@echo "$(BLUE)Running tests in watch mode...$(NC)"
	$(PYTHON) -m pytest --looponfail $(TEST_PATH)

##@ Code Quality
lint: ## Run code linting
	@echo "$(BLUE)Running linting...$(NC)"
	flake8 $(SRC_PATH) --max-line-length=100 --ignore=E203,W503
	mypy $(SRC_PATH) --ignore-missing-imports

format: ## Format code with black and isort
	@echo "$(BLUE)Formatting code...$(NC)"
	black $(SRC_PATH) tests/ --line-length=100
	isort $(SRC_PATH) tests/ --profile=black

format-check: ## Check code formatting without making changes
	@echo "$(BLUE)Checking code formatting...$(NC)"
	black $(SRC_PATH) tests/ --check --line-length=100
	isort $(SRC_PATH) tests/ --check-only --profile=black

security: ## Run security checks
	@echo "$(BLUE)Running security checks...$(NC)"
	bandit -r $(SRC_PATH) -f json -o security-report.json || true
	safety check --json --output safety-report.json || true
	@echo "$(GREEN)Security reports generated: security-report.json, safety-report.json$(NC)"

check-all: format-check lint security test ## Run all code quality checks

##@ Database
migration-create: ## Create new database migration (usage: make migration-create MESSAGE="description")
	@echo "$(BLUE)Creating database migration...$(NC)"
	alembic revision --autogenerate -m "$(MESSAGE)"

migration-upgrade: ## Apply database migrations
	@echo "$(BLUE)Applying database migrations...$(NC)"
	alembic upgrade head

migration-downgrade: ## Rollback database migration (usage: make migration-downgrade REVISION="-1")
	@echo "$(BLUE)Rolling back database migration...$(NC)"
	alembic downgrade $(REVISION)

migration-history: ## Show migration history
	@echo "$(BLUE)Database migration history:$(NC)"
	alembic history

migration-current: ## Show current migration
	@echo "$(BLUE)Current database migration:$(NC)"
	alembic current

##@ Application
run: ## Run application in production mode
	@echo "$(BLUE)Starting application in production mode...$(NC)"
	uvicorn src.main:app --host 0.0.0.0 --port 8000

run-dev: ## Run application in development mode
	@echo "$(BLUE)Starting application in development mode...$(NC)"
	uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug

run-frontend: ## Run Streamlit frontend
	@echo "$(BLUE)Starting Streamlit frontend...$(NC)"
	streamlit run frontend/main.py --server.port 8501

##@ Kafka
kafka-consumer: ## Run Kafka consumer for blog posts
	@echo "$(BLUE)Starting Kafka consumer...$(NC)"
	$(PYTHON) scripts/kafka_consumer.py

kafka-producer-sample: ## Send sample blog posts to Kafka
	@echo "$(BLUE)Sending sample messages to Kafka...$(NC)"
	$(PYTHON) scripts/kafka_producer_sample.py

kafka-producer-bulk: ## Send sample blog posts to Kafka in bulk
	@echo "$(BLUE)Sending bulk messages to Kafka...$(NC)"
	$(PYTHON) scripts/kafka_producer_sample.py --mode bulk

kafka-setup: ## Setup Kafka with Docker (requires Docker)
	@echo "$(BLUE)Setting up Kafka with Docker...$(NC)"
	@echo "$(YELLOW)Note: This requires Docker to be installed$(NC)"
	docker-compose -f docker/kafka-compose.yml up -d

kafka-teardown: ## Stop and remove Kafka containers
	@echo "$(BLUE)Stopping Kafka containers...$(NC)"
	docker-compose -f docker/kafka-compose.yml down

##@ Scheduler
scheduler-status: ## Get scheduler status
	@echo "$(BLUE)Getting scheduler status...$(NC)"
	curl -s http://localhost:8000/api/v1/scheduler/status | python -m json.tool

scheduler-test-cleanup: ## Test blog cleanup (dry run)
	@echo "$(BLUE)Testing blog cleanup (dry run)...$(NC)"
	@echo "$(YELLOW)Note: This requires authentication token$(NC)"
	curl -X POST "http://localhost:8000/api/v1/scheduler/test/blog-cleanup" \
		-H "Authorization: Bearer YOUR_TOKEN" | python -m json.tool

scheduler-cleanup-preview: ## Preview what would be cleaned up
	@echo "$(BLUE)Getting cleanup preview...$(NC)"
	@echo "$(YELLOW)Note: This requires authentication token$(NC)"
	curl -s "http://localhost:8000/api/v1/scheduler/cleanup/preview?retention_days=30" \
		-H "Authorization: Bearer YOUR_TOKEN" | python -m json.tool

scheduler-health: ## Check scheduler health
	@echo "$(BLUE)Checking scheduler health...$(NC)"
	curl -s http://localhost:8000/api/v1/scheduler/health | python -m json.tool

##@ Docker
docker-build: ## Build Docker image
	@echo "$(BLUE)Building Docker image...$(NC)"
	docker build -t $(PROJECT_NAME) .

docker-run: ## Run Docker container
	@echo "$(BLUE)Running Docker container...$(NC)"
	docker run -p 8000:8000 --env-file .env $(PROJECT_NAME)

docker-compose-up: ## Start services with docker-compose
	@echo "$(BLUE)Starting services with docker-compose...$(NC)"
	docker-compose up -d

docker-compose-down: ## Stop docker-compose services
	@echo "$(BLUE)Stopping docker-compose services...$(NC)"
	docker-compose down

docker-compose-logs: ## Show docker-compose logs
	@echo "$(BLUE)Docker-compose logs:$(NC)"
	docker-compose logs -f

##@ Development Tools
shell: ## Start Python shell with app context
	@echo "$(BLUE)Starting Python shell...$(NC)"
	$(PYTHON) -i -c "from src.main import app; from src.db.database import SessionLocal"

jupyter: ## Start Jupyter notebook
	@echo "$(BLUE)Starting Jupyter notebook...$(NC)"
	jupyter notebook --ip=0.0.0.0 --port=8888 --no-browser --allow-root

##@ Utilities
install-hooks: ## Install pre-commit hooks
	@echo "$(BLUE)Installing pre-commit hooks...$(NC)"
	pre-commit install

check-env: ## Check environment setup
	@echo "$(BLUE)Environment Check:$(NC)"
	@echo "Python version: $$($(PYTHON) --version)"
	@echo "Pip version: $$($(PIP) --version)"
	@echo "Project directory: $$(pwd)"
	@echo "Virtual environment: $$VIRTUAL_ENV"
	@echo "Database URL: $$DATABASE_URL"

create-env: ## Create example .env file
	@echo "$(BLUE)Creating .env file from template...$(NC)"
	cp .env.example .env
	@echo "$(YELLOW)Please edit .env file with your configuration$(NC)"

backup-db: ## Backup database
	@echo "$(BLUE)Creating database backup...$(NC)"
	@mkdir -p backups
	pg_dump $$DATABASE_URL > backups/backup_$$(date +%Y%m%d_%H%M%S).sql
	@echo "$(GREEN)Database backup created in backups/$(NC)"

logs: ## Show application logs
	@echo "$(BLUE)Application logs:$(NC)"
	tail -f logs/app.log

##@ CI/CD
ci-test: ## Run CI test suite
	@echo "$(BLUE)Running CI test suite...$(NC)"
	$(PYTHON) -m pytest $(TEST_PATH) --cov=$(SRC_PATH) --cov-report=xml --junitxml=test-results.xml

ci-quality: ## Run CI quality checks
	@echo "$(BLUE)Running CI quality checks...$(NC)"
	black $(SRC_PATH) tests/ --check --line-length=100
	isort $(SRC_PATH) tests/ --check-only --profile=black
	flake8 $(SRC_PATH) --max-line-length=100
	mypy $(SRC_PATH) --ignore-missing-imports
	bandit -r $(SRC_PATH)
	safety check

ci-all: ci-quality ci-test ## Run all CI checks

##@ Monitoring
health-check: ## Check application health
	@echo "$(BLUE)Checking application health...$(NC)"
	curl -f http://localhost:8000/health || echo "$(RED)Application is not healthy$(NC)"

api-docs: ## Open API documentation
	@echo "$(BLUE)Opening API documentation...$(NC)"
	@echo "API docs available at: http://localhost:8000/docs"
	@echo "ReDoc available at: http://localhost:8000/redoc"

##@ Data Management
seed-data: ## Seed database with sample data
	@echo "$(BLUE)Seeding database with sample data...$(NC)"
	$(PYTHON) -c "from scripts.seed_data import seed_database; seed_database()"

clear-data: ## Clear all data from database
	@echo "$(RED)WARNING: This will delete all data!$(NC)"
	@read -p "Are you sure? (y/N): " confirm && [ "$$confirm" = "y" ]
	$(PYTHON) -c "from scripts.clear_data import clear_database; clear_database()"

##@ Performance
profile: ## Profile application performance
	@echo "$(BLUE)Profiling application...$(NC)"
	$(PYTHON) -m cProfile -o profile.stats -m uvicorn src.main:app
	@echo "$(GREEN)Profile saved to profile.stats$(NC)"

benchmark: ## Run performance benchmarks
	@echo "$(BLUE)Running performance benchmarks...$(NC)"
	$(PYTHON) scripts/benchmark.py

##@ Documentation
docs-build: ## Build documentation
	@echo "$(BLUE)Building documentation...$(NC)"
	@echo "$(YELLOW)Documentation build not implemented yet$(NC)"

docs-serve: ## Serve documentation locally
	@echo "$(BLUE)Serving documentation...$(NC)"
	@echo "$(YELLOW)Documentation serve not implemented yet$(NC)"

##@ Troubleshooting
debug: ## Run application in debug mode
	@echo "$(BLUE)Starting application in debug mode...$(NC)"
	$(PYTHON) -m debugpy --listen 0.0.0.0:5678 --wait-for-client -m uvicorn src.main:app --reload

check-deps: ## Check for dependency issues
	@echo "$(BLUE)Checking dependencies...$(NC)"
	$(PIP) check
	$(PYTHON) -c "import pkg_resources; pkg_resources.require(open('requirements.txt', mode='r').read().splitlines())"

fix-imports: ## Fix import issues
	@echo "$(BLUE)Fixing imports...$(NC)"
	isort $(SRC_PATH) tests/ --profile=black

##@ Quick Commands
up: docker-compose-up ## Quick start with docker-compose
down: docker-compose-down ## Quick stop docker-compose
dev: run-dev ## Quick development server start
test-quick: test-fast ## Quick test run