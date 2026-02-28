"""Setup script for db_validator."""

from setuptools import setup, find_packages

setup(
    name="db-validator",
    version="1.0.0",
    description="Database schema and data quality validation tool",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="db_validator contributors",
    python_requires=">=3.10",
    packages=find_packages(exclude=["tests*"]),
    install_requires=[
        "sqlalchemy>=2.0",
        "psycopg2-binary",
        "mysql-connector-python",
        "pyyaml",
        "typer[all]",
        "rich",
        "jinja2",
    ],
    extras_require={
        "dev": [
            "pytest",
            "pytest-cov",
            "ruff",
            "mypy",
        ],
    },
    entry_points={
        "console_scripts": [
            "db-validate=db_validator.cli:app",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
)
