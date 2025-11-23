# --- STAGE 1: React Frontend Build ---
FROM node:20-slim as frontend

# Set the working directory for the React client.
WORKDIR /usr/src/app/ui

# Copy package files
COPY ui/package.json ui/package-lock.json ./

# Install frontend dependencies
RUN npm install

# Copy all React source code
COPY ui/src ./src
COPY ui/public ./public

# Build the static assets for production
RUN npm run build


# --- STAGE 2: Django Backend and Final Image ---
FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED 1
ENV PYTHONDONTWRITEBYTECODE 1

# --- CRITICAL FIX 1: Update settings module path ---
# The path inside the container is now /usr/src/app/app/settings.py, so the module is 'app.app.settings'
ENV DJANGO_SETTINGS_MODULE=app.app.settings 
ENV PORT 8000

# Set the working directory for the Django project root inside the container
WORKDIR /usr/src/app

# Install dependencies
COPY be/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt --default-timeout=100

# Copy the entire backend and settings (copies local 'be/app' to container './app')
COPY be/app ./app

# CRITICAL STEP: Copy the built React static files from the frontend stage 
COPY --from=frontend /usr/src/app/ui/build ./client_build_temp

# Run Django's collectstatic command to gather all static files
# The manage.py script is still in the root of the 'app' project folder: ./app/manage.py
RUN python app/manage.py collectstatic --noinput

# Expose the port
EXPOSE 8000

# --- CRITICAL FIX 2: Update Gunicorn WSGI path ---
# The WSGI file is now located at /usr/src/app/app/wsgi.py, so the module is 'app.app.wsgi'
CMD ["gunicorn", "app.app.wsgi:application", "--bind", "0.0.0.0:8000"]