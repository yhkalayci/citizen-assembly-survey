# Citizen Assembly Survey

This repository contains the source code for the Citizen Assembly Survey platform, consisting of a Django backend and a React frontend.

## Project Structure

- `be/`: Backend code (Django)
- `ui/`: Frontend code (React/Vite)

---

## Backend Setup

The backend is built with Django and Django Rest Framework.

### Prerequisites

- Python 3.9+
- `pip` (Python package manager)
- `virtualenv` (recommended)

### 1. Navigate to the Backend Directory

```bash
cd be
```

### 2. Create and Activate a Virtual Environment

It is highly recommended to use a virtual environment to manage dependencies.

```bash
# Create virtual environment
python3 -m venv env

# Activate virtual environment
# On macOS/Linux:
source env/bin/activate
# On Windows:
# env\Scripts\activate
```

### 3. Install Dependencies

Install the required Python packages listed in `requirements.txt`.

```bash
pip install -r requirements.txt
```

### 4. Database Migration

Navigate to the application directory and run migrations to set up the database schema.

```bash
cd app
python manage.py migrate
```

### 5. Populate Initial Data

Run the population script to seed the database with the necessary topics, attributes, and question configurations.

```bash
python populate_questions.py
```

### 6. Run the Development Server

Start the Django development server.

```bash
python manage.py runserver
```

The backend API will be available at `http://localhost:8000`.

---

## Frontend Setup

The frontend is a Single Page Application built with React and Vite.

### Prerequisites

- Node.js (v16+ recommended)
- `npm` or `yarn`

### 1. Navigate to the Frontend Directory

From the root of the repository:

```bash
cd ui
```

### 2. Install Dependencies

Install the required Node.js packages.

```bash
npm install
```

### 3. Run the Development Server

Start the frontend development server.

```bash
npm run dev
```

The application will typically run at `http://localhost:5173` (check the terminal output for the exact URL).

## Development Workflow

1.  Start the **Backend** server in one terminal.
2.  Start the **Frontend** server in another terminal.
3.  Open the frontend URL in your browser to access the application.



## Setup

```bash
cd /be/app
python manage.py migrate
python manage.py shell
> from populate_questions import populate
> populate()

python manage.py createsuperuser
    > admin
    > admin
python manage.py runserver -> it will start serving at :8000

cd /ui
npm install
modify /ui/public/config.js to point to local backend:
    API_BASE_URL: "http://127.0.0.1:8000/api/survey"
npm run dev 
```
