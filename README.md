# DataScrape - Web Scraper Desktop Application

A comprehensive web scraping desktop application built with Python 3.11 and PySide6, featuring MVC architecture, service layer pattern, and PostgreSQL database integration.

## Tech Stack

- **Programming Language**: Python 3.11
- **GUI Framework**: PySide6 (Qt for Python)
- **Static Scraping**: Scrapy - production-grade crawling framework
- **Dynamic Scraping**: Playwright - headless Chromium/Firefox for JavaScript-heavy sites
- **AI Extraction Tool**: Claude API and LangChain
- **Task Scheduling**: Celery and Redis for distributed asynchronous parallel task execution
- **Data Validation**: Pandas and Pydantic
- **Local Database**: PostgreSQL
- **Export Library**: Pandas

## Architecture

The application follows MVC (Model-View-Controller) architecture with additional service layer:

- **Models**: Data classes for Job and ScrapedData using Pydantic
- **Views**: PySide6 GUI components (MainWindow, DashboardView, DataView, ScraperView)
- **Controllers**: Handle user interactions and coordinate between views and services
- **Services**: Business logic for web scraping operations
- **DAO (Data Access Object)**: Database operations for PostgreSQL

## Features

- **Dashboard**: Overview of scraping metrics, active jobs, and recent extractions
- **Data Management**: View, filter, search, and export scraped data
- **Job Management**: Create, monitor, and manage scraping jobs
- **Scheduling**: Automated job scheduling with Celery
- **AI-Powered Extraction**: Use Claude API for intelligent data extraction
- **Multi-Source Support**: Scrape from LinkedIn, company websites, industry portals, etc.

## Installation

1. Clone the repository
2. Create and activate a virtual environment:
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Set up PostgreSQL database and configure connection
5. Set up Redis for Celery (if using task scheduling)
6. Run the application with the virtual environment Python:
   ```powershell
   .\.venv\Scripts\python.exe .\main.py
   ```

If you see `ModuleNotFoundError: No module named 'PySide6'`, you are likely using a different Python installation instead of the project's `.venv`.

## Quick Start For This Repo

This repository already contains a `.venv` folder. If you are working in this copy of the project, you can usually launch it directly with:

```powershell
.\.venv\Scripts\python.exe .\main.py
```

If that environment is missing packages, reinstall them with:

```powershell
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
```

Avoid running the app with a different interpreter such as `C:\Users\jeann\.local\bin\python3.14.exe` unless you have installed the project dependencies there too.

## Database Setup

Create the following tables in PostgreSQL:

```sql
CREATE TABLE jobs (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    url TEXT NOT NULL,
    status VARCHAR(50) NOT NULL,
    progress FLOAT DEFAULT 0,
    records INTEGER DEFAULT 0,
    countries INTEGER DEFAULT 0,
    schedule VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE scraped_data (
    id SERIAL PRIMARY KEY,
    linkedin_url TEXT,
    company_name VARCHAR(255) NOT NULL,
    contact_person VARCHAR(255) NOT NULL,
    job_title VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(50),
    industry VARCHAR(100),
    location VARCHAR(100),
    website_url TEXT,
    source VARCHAR(100),
    extracted_at TIMESTAMP DEFAULT NOW()
);
```

## Usage

1. Launch the application
2. Navigate through the sidebar: Dashboard, Extracted Data, Scraper Jobs
3. Create new scraping jobs from the Scraper Jobs view
4. Monitor job progress on the Dashboard
5. View and export scraped data from the Extracted Data view

## Development

The GUI is implemented first with placeholders for the scraping logic. The service layer and DAO are structured but contain placeholder implementations. Future development should focus on:

1. Implementing the actual scraping logic in `services/scraping_service.py`
2. Adding Celery tasks for job scheduling
3. Integrating Claude API for AI extraction
4. Adding more views for scheduler, proxy settings, etc.
5. Implementing data export functionality

## License

[Add your license here]
