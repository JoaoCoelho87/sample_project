#!/usr/bin/env bash
# Startup script for B2B ETL project

echo "=========================================="
echo "B2B E-Commerce ETL System - Startup"
echo "=========================================="
echo ""

# Check Python installation
if command -v python3 &> /dev/null; then
    PYTHON_BIN=python3
elif command -v python &> /dev/null; then
    PYTHON_BIN=python
else
    echo "❌ Python is not installed. Please install Python 3.11+"
    exit 1
fi

# Check Docker installation
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker"
    exit 1
fi

# Check Docker Compose installation
if docker compose version &> /dev/null; then
    COMPOSE_CMD="docker compose"
elif command -v docker-compose &> /dev/null; then
    COMPOSE_CMD="docker-compose"
else
    echo "❌ Docker Compose is not installed. Please install Docker Compose"
    exit 1
fi

echo "✓ All prerequisites found"
echo ""

# Create .env if it doesn't exist
if [ ! -f .env ]; then
    echo "[1/5] Creating .env file..."
    cp .env.example .env
    echo "✓ .env created"
else
    echo "[1/5] .env file already exists"
fi
echo ""

# Start Docker services
echo "[2/5] Starting Docker services..."
$COMPOSE_CMD up -d
echo "✓ Docker services started (waiting 30 seconds for initialization)"
sleep 30
echo ""

# Check service health
echo "[3/5] Checking service health..."
$COMPOSE_CMD ps
echo ""

# Install Python dependencies
echo "[4/5] Installing Python dependencies..."
$PYTHON_BIN -m pip install -q -r requirements.txt
echo "✓ Dependencies installed"
echo ""

# Run setup script
echo "[5/5] Running ETL setup..."
$PYTHON_BIN setup.py
echo ""

echo "=========================================="
echo "✓ Startup complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Access Airflow: http://localhost:8080"
echo "2. Login with: admin / admin"
echo "3. View reports: $PYTHON_BIN view_reports.py"
echo "4. Check health: $PYTHON_BIN test_connection.py"
echo ""
