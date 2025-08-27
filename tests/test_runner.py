#!/usr/bin/env python3
"""
Test runner script for the FastAPI application
Provides different test execution modes and reporting
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path


def run_command(cmd, description):
    """Run a command and handle output"""
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Command: {' '.join(cmd)}")
    print('='*60)
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Command failed with return code {e.returncode}")
        print("STDOUT:", e.stdout)
        print("STDERR:", e.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description="FastAPI Test Runner")
    parser.add_argument(
        "--type",
        choices=["unit", "integration", "all", "specific"],
        default="unit",
        help="Type of tests to run"
    )
    parser.add_argument(
        "--module",
        help="Specific test module to run (e.g., test_auth, test_blog)"
    )
    parser.add_argument(
        "--coverage",
        action="store_true",
        help="Run tests with coverage report"
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose output"
    )
    parser.add_argument(
        "--parallel",
        "-n",
        type=int,
        help="Run tests in parallel (number of workers)"
    )
    parser.add_argument(
        "--markers",
        help="Run tests with specific markers (e.g., 'not slow')"
    )
    parser.add_argument(
        "--html-report",
        action="store_true",
        help="Generate HTML coverage report"
    )
    parser.add_argument(
        "--xml-report",
        action="store_true",
        help="Generate XML coverage report for CI"
    )
    
    args = parser.parse_args()
    
    # Base pytest command
    cmd = ["python", "-m", "pytest"]
    
    # Add verbosity
    if args.verbose:
        cmd.extend(["-v", "-s"])
    else:
        cmd.append("-q")
    
    # Add parallel execution
    if args.parallel:
        cmd.extend(["-n", str(args.parallel)])
    
    # Add markers
    if args.markers:
        cmd.extend(["-m", args.markers])
    
    # Add coverage
    if args.coverage:
        cmd.extend([
            "--cov=src",
            "--cov-report=term-missing"
        ])
        
        if args.html_report:
            cmd.append("--cov-report=html:htmlcov")
            
        if args.xml_report:
            cmd.append("--cov-report=xml")
    
    # Determine test path based on type
    if args.type == "unit":
        test_path = "tests/unit/"
        description = "Unit Tests"
    elif args.type == "integration":
        test_path = "tests/integration/"
        description = "Integration Tests"
    elif args.type == "all":
        test_path = "tests/"
        description = "All Tests"
    elif args.type == "specific":
        if not args.module:
            print("Error: --module required when --type=specific")
            sys.exit(1)
        test_path = f"tests/unit/test_{args.module}.py"
        description = f"Specific Module Tests: {args.module}"
        
        # Check if file exists
        if not Path(test_path).exists():
            # Try integration tests
            test_path = f"tests/integration/test_{args.module}.py"
            if not Path(test_path).exists():
                print(f"Error: Test module {args.module} not found in unit or integration tests")
                sys.exit(1)
    
    cmd.append(test_path)
    
    # Run the tests
    success = run_command(cmd, description)
    
    # Additional reporting
    if args.coverage and args.html_report:
        print(f"\n{'='*60}")
        print("Coverage HTML report generated at: htmlcov/index.html")
        print("Open in browser with: open htmlcov/index.html")
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()


# Additional utility functions for CI/CD
class TestSuite:
    """Test suite management utilities"""
    
    @staticmethod
    def run_unit_tests():
        """Run only unit tests"""
        return subprocess.run([
            "python", "-m", "pytest", 
            "tests/unit/", 
            "-v", 
            "--tb=short"
        ]).returncode == 0
    
    @staticmethod
    def run_integration_tests():
        """Run only integration tests"""
        return subprocess.run([
            "python", "-m", "pytest", 
            "tests/integration/", 
            "-v", 
            "--tb=short"
        ]).returncode == 0
    
    @staticmethod
    def run_fast_tests():
        """Run fast tests (exclude slow markers)"""
        return subprocess.run([
            "python", "-m", "pytest", 
            "-m", "not slow",
            "-v"
        ]).returncode == 0
    
    @staticmethod
    def run_with_coverage():
        """Run tests with full coverage report"""
        return subprocess.run([
            "python", "-m", "pytest", 
            "--cov=src",
            "--cov-report=html",
            "--cov-report=term-missing",
            "--cov-report=xml",
            "tests/"
        ]).returncode == 0
    
    @staticmethod 
    def run_specific_markers(markers: str):
        """Run tests with specific markers"""
        return subprocess.run([
            "python", "-m", "pytest",
            "-m", markers,
            "-v"
        ]).returncode == 0


# Example usage patterns
"""
# Run unit tests only
python tests/test_runner.py --type unit

# Run integration tests with coverage
python tests/test_runner.py --type integration --coverage

# Run specific module tests
python tests/test_runner.py --type specific --module auth

# Run all tests with HTML coverage report
python tests/test_runner.py --type all --coverage --html-report

# Run tests in parallel
python tests/test_runner.py --type unit --parallel 4

# Run tests excluding slow ones
python tests/test_runner.py --type all --markers "not slow"

# Run only database-related tests
python tests/test_runner.py --type all --markers "requires_db"

# Verbose output with coverage
python tests/test_runner.py --type all --verbose --coverage --html-report
"""